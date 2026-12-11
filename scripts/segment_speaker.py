#!/usr/bin/env python3
"""Create a same-size, same-clock VP9 alpha foreground from a CFR speaker video.

Install requirements-segmentation.txt in a Python 3.10–3.12 environment. This
uses the model bundled in MediaPipe and requires ffmpeg/ffprobe on PATH. The
transparent result has no audio; play the source audio once in the composition.
Inspect hair edges and motion in the resulting composite, since segmentation
is approximate. Variable-frame-rate inputs must be converted to CFR first.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid


class SegmentError(Exception):
    pass


def metadata(path: Path) -> dict:
    try:
        p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                            '-count_frames', '-show_entries',
                            'stream=width,height,r_frame_rate,avg_frame_rate,nb_read_frames:stream_tags=alpha_mode',
                            '-of', 'json', str(path)], capture_output=True, text=True, check=True)
        streams = json.loads(p.stdout)['streams']
        if len(streams) != 1:
            raise SegmentError('No video stream found.')
        s = streams[0]
        width, height = int(s['width']), int(s['height'])
        avg, nominal = Fraction(s['avg_frame_rate']), Fraction(s['r_frame_rate'])
        frames = int(s['nb_read_frames'])
        if width <= 0 or height <= 0 or avg <= 0 or nominal <= 0 or frames <= 0:
            raise SegmentError('Invalid video dimensions, frame rate or frame count.')
        if avg != nominal:
            raise SegmentError('Input frame rates differ; convert variable-rate video to constant frame rate first.')
        if width % 2 or height % 2:
            raise SegmentError('VP9 alpha requires even source dimensions; convert to an even width and height first.')
        return {'width': width, 'height': height, 'fps': avg, 'frames': frames,
                'alpha': s.get('tags', {}).get('alpha_mode')}
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError, ZeroDivisionError, json.JSONDecodeError) as exc:
        raise SegmentError(f'Cannot probe video: {exc}') from exc


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--video', required=True, type=Path, help='Constant-frame-rate input speaker video')
    p.add_argument('--out', required=True, type=Path, help='New .webm file; original audio is not copied')
    p.add_argument('--threshold-low', type=float, default=.20, help='Mask value made fully transparent (default .20)')
    p.add_argument('--threshold-high', type=float, default=.70, help='Mask value made fully opaque (default .70)')
    p.add_argument('--largest-component', action='store_true', help='Suppress disconnected mask debris; may remove detached hands')
    p.add_argument('--clip-top', type=float, default=0, help='Optional fraction of source height to clear at top (0–0.9); inspect all frames')
    args = p.parse_args(argv)
    video, output = args.video.expanduser().resolve(), args.out.expanduser().resolve()
    if not video.is_file(): raise SegmentError(f'Input video not found: {video}')
    if output.suffix.lower() != '.webm': raise SegmentError('Output must have a .webm extension.')
    if output.exists(): raise SegmentError(f'Output exists; choose a new path: {output}')
    if not (0 <= args.threshold_low < args.threshold_high <= 1):
        raise SegmentError('Thresholds must satisfy 0 <= low < high <= 1.')
    if not math.isfinite(args.clip_top) or not 0 <= args.clip_top <= .9:
        raise SegmentError('--clip-top must be between 0 and .9.')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise SegmentError('ffmpeg and ffprobe are required on PATH.')
    try:
        import cv2
        import mediapipe as mp
        import numpy as np
    except ImportError as exc:
        raise SegmentError('Missing segmentation dependencies. Use Python 3.10–3.12 and install scripts/requirements-segmentation.txt.') from exc
    if not hasattr(mp, 'solutions'):
        raise SegmentError('Expected MediaPipe 0.10.21 with solutions.selfie_segmentation.')
    source = metadata(video)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f'.{output.stem}.{uuid.uuid4().hex}.partial.webm')
    fps = source['fps']
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-f', 'rawvideo',
           '-pix_fmt', 'rgba', '-s', f"{source['width']}x{source['height']}",
           '-r', f'{fps.numerator}/{fps.denominator}', '-i', '-', '-an', '-c:v', 'libvpx-vp9',
           '-pix_fmt', 'yuva420p', '-auto-alt-ref', '0', '-deadline', 'realtime',
           '-cpu-used', '7', '-b:v', '2M', str(partial)]
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened(): raise SegmentError('OpenCV could not open the input video.')
    count = 0
    process = None
    try:
        with tempfile.TemporaryFile(mode='w+t', encoding='utf-8', dir=output.parent) as log:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
            try:
                with mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=1) as segment:
                    while True:
                        ok, bgr = capture.read()
                        if not ok: break
                        if bgr.shape[:2] != (source['height'], source['width']):
                            raise SegmentError('Frame dimensions changed in the input video.')
                        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                        mask = segment.process(rgb).segmentation_mask
                        if args.largest_component:
                            n, labels, stats, _ = cv2.connectedComponentsWithStats((mask > .4).astype(np.uint8), 8)
                            if n > 1:
                                largest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
                                keep = cv2.dilate((labels == largest).astype(np.uint8), np.ones((7, 7), np.uint8))
                                mask = mask * keep
                        alpha = (np.clip((mask - args.threshold_low) / (args.threshold_high - args.threshold_low), 0, 1) * 255).astype(np.uint8)
                        alpha[:round(source['height'] * args.clip_top), :] = 0
                        process.stdin.write(np.dstack((rgb, alpha)).tobytes())
                        count += 1
                        if count % 250 == 0: print(f'Processed {count}/{source["frames"]} frames', flush=True)
            except BrokenPipeError:
                raise SegmentError('FFmpeg stopped while encoding; check FFmpeg supports libvpx-vp9.') from None
            finally:
                process.stdin.close()
                status = process.wait()
            if status:
                log.seek(0)
                raise SegmentError(f'FFmpeg exited {status}: {log.read()[-1500:]}')
        if count != source['frames']:
            raise SegmentError(f'Decoded {count} frames but ffprobe found {source["frames"]}; refusing incomplete output.')
        result = metadata(partial)
        if result['frames'] != count or result['fps'] != fps or result['alpha'] != '1':
            raise SegmentError('Output failed frame count, frame rate or VP9 alpha validation.')
        if output.exists(): raise SegmentError(f'Output appeared during processing: {output}')
        partial.rename(output)
        print(json.dumps({'output': str(output), 'frames': count, 'fps': str(fps), 'width': source['width'],
                          'height': source['height'], 'durationSeconds': round(float(count / fps), 3),
                          'alpha': True}, ensure_ascii=False, indent=2))
    finally:
        capture.release()
        if partial.exists(): partial.unlink()
    return 0


if __name__ == '__main__':
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except (SegmentError, OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise SystemExit(1)
