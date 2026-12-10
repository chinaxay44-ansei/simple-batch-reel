"""Extract reference frames at 0, 2, 4... seconds and label contact sheets."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from contact_sheet import make_sheets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='New output directory; choose D/E or another spacious disk.')
    parser.add_argument('--step', type=float, default=2)
    args = parser.parse_args()
    video=args.video.expanduser().resolve(); out=args.out.expanduser().resolve()
    if not video.is_file():
        parser.error(f'Video does not exist: {video}')
    if out.exists():
        parser.error(f'Output already exists: {out}; choose a new directory.')
    if not math.isfinite(args.step) or args.step <= 0:
        parser.error('--step must be finite and positive.')
    for tool in ['ffprobe','ffmpeg']:
        if not shutil.which(tool):
            parser.error(f'{tool} is required on PATH.')
    probe=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)],check=True,capture_output=True,text=True,encoding='utf-8')
    metadata=json.loads(probe.stdout)
    stream=next((s for s in metadata.get('streams',[]) if s.get('codec_type')=='video'),None)
    if stream is None:
        parser.error('Input has no video stream.')
    duration=float(metadata.get('format',{}).get('duration') or stream.get('duration') or 0)
    if not math.isfinite(duration) or duration <= 0:
        parser.error('Input has no valid positive duration.')
    count=math.ceil(duration/args.step)
    out.mkdir(parents=True)
    frames=out/'frames';frames.mkdir()
    records=[];files=[]
    for i in range(count):
        seconds=round(i*args.step,6)
        output=frames/f'frame-{i+1:05d}.jpg'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',str(seconds),'-i',str(video),'-map','0:v:0','-frames:v','1','-vf','scale=480:480:force_original_aspect_ratio=decrease','-q:v','2',str(output)],check=True,capture_output=True)
        if not output.is_file() or output.stat().st_size==0:
            raise RuntimeError(f'No frame available at {seconds}s.')
        records.append({'seconds':seconds,'file':str(output.relative_to(out)).replace('\\','/')})
        files.append(output)
    sheets=make_sheets(files,out,[r['seconds'] for r in records])
    result={'source':str(video),'durationSeconds':duration,'stepSeconds':args.step,'frames':records,'contactSheets':[p.name for p in sheets]}
    (out/'sampling.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':'sampled','count':len(records),'out':str(out),'contactSheets':result['contactSheets']},ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8');sys.stderr.reconfigure(encoding='utf-8')
    try:
        main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as error:
        print(json.dumps({'status':'failed','error':str(error)},ensure_ascii=False),file=sys.stderr)
        raise SystemExit(1)
