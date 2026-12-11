#!/usr/bin/env python3
"""Validate a portable ranking-video project config before rendering.

Paths in config are relative to its enclosing public directory. Use --final to
require actual source video and render-ready contents. This checks deterministic
invariants; visually inspect all frames and verify spoken facts and logo fidelity.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validate(data, public_dir, final=False, probe=True):
    errors, warnings = [], []
    def err(msg): errors.append(msg)
    def warn(msg): warnings.append(msg)
    if not isinstance(data, dict):
        return ['config must be a JSON object'], []
    for key in ('width', 'height', 'fps'):
        val = data.get(key)
        if not number(val) or not float(val).is_integer() or val <= 0:
            err(f'{key}: expected positive integer')
    duration = data.get('durationSeconds')
    if not number(duration) or duration <= 0:
        err('durationSeconds: expected positive finite number')
        duration = 0
    for key in ('titleTop', 'titleHighlight'):
        if not isinstance(data.get(key), str): err(f'{key}: expected string (may be empty)')

    def check_path(value, label):
        if not isinstance(value, str) or not value.strip():
            err(f'{label}: expected non-empty relative path'); return None
        # URL, query, drive letter, backslash and traversal must not reach renderer.
        pure = PurePosixPath(value)
        if ('\\' in value or pure.is_absolute() or any(x in ('..', '.') for x in value.split('/'))
                or re.match(r'^[A-Za-z]:', value) or '://' in value or '?' in value or '#' in value):
            err(f'{label}: must be a relative public/ path using / without traversal, URL, query or fragment: {value!r}'); return None
        root = public_dir.resolve()
        target = (root / Path(*pure.parts)).resolve()
        try: target.relative_to(root)
        except ValueError:
            err(f'{label}: resolves outside public/: {value!r}'); return None
        if not target.is_file(): err(f'{label}: file not found: {target}'); return None
        return target

    video = data.get('video')
    if video is None:
        if final: err('video: null is allowed only for demo; --final requires real source video')
        else: warn('video: null, demo background only')
        source = None
    else:
        source = check_path(video, 'video')
    rows = data.get('rows')
    ids = []
    if not isinstance(rows, list) or not rows:
        err('rows: expected a non-empty array'); rows = []
    for i, row in enumerate(rows):
        label = f'rows[{i}]'
        if not isinstance(row, dict): err(f'{label}: expected object'); continue
        rid = row.get('id')
        if not isinstance(rid, str) or not rid.strip(): err(f'{label}.id: required non-empty string')
        elif rid in ids: err(f'{label}.id: duplicate {rid!r}')
        else: ids.append(rid)
        for key in ('label', 'color', 'textColor'):
            if not isinstance(row.get(key), str) or not row[key].strip(): err(f'{label}.{key}: required non-empty string')
    layout = data.get('layout')
    if not isinstance(layout, dict): err('layout: required object'); layout = {}
    fractions = ('boardTop','boardBottom','captionTop','captionHeight','boardLeft','boardWidth','popTop')
    for key in fractions:
        x = layout.get(key)
        if not number(x) or not 0 <= x <= 1: err(f'layout.{key}: expected number in [0,1]')
    for key in ('popScale','popInSeconds','holdSeconds','flySeconds'):
        x = layout.get(key)
        if not number(x) or x <= 0: err(f'layout.{key}: expected positive finite number')
    def pair_in_unit(start, size):
        return number(layout.get(start)) and number(layout.get(size)) and layout[start] + layout[size] <= 1
    if all(number(layout.get(x)) for x in ('boardTop','boardBottom')) and layout['boardTop'] >= layout['boardBottom']:
        err('layout.boardTop must be less than boardBottom')
    if number(layout.get('boardWidth')) and (layout['boardWidth'] <= 0 or not pair_in_unit('boardLeft','boardWidth')):
        err('layout.boardLeft + boardWidth must fit within frame and width be positive')
    if number(layout.get('captionHeight')) and (layout['captionHeight'] <= 0 or not pair_in_unit('captionTop','captionHeight')):
        err('layout.captionTop + captionHeight must fit within frame and height be positive')
    entrance = sum(layout.get(k, 0) if number(layout.get(k)) and layout[k] > 0 else 0 for k in ('popInSeconds','holdSeconds','flySeconds'))
    items = data.get('items')
    if not isinstance(items, list): err('items: expected array'); items = []
    valid_items = []
    for i, item in enumerate(items):
        label = f'items[{i}]'
        if not isinstance(item, dict): err(f'{label}: expected object'); continue
        if not isinstance(item.get('name'), str) or not item['name'].strip(): err(f'{label}.name: required non-empty string')
        if item.get('rowId') not in ids: err(f'{label}.rowId: unknown row {item.get("rowId")!r}')
        at = item.get('at')
        if not number(at) or at < 0 or at >= duration:
            err(f'{label}.at: expected seconds in [0, durationSeconds)')
        else:
            valid_items.append((at, i, item))
            if at + entrance > duration + 1e-9: err(f'{label}: entrance finishes after video end; item cannot settle')
        check_path(item.get('image'), f'{label}.image')
        if 'lane' in item and (isinstance(item['lane'], bool) or item['lane'] not in (0,1)):
            err(f'{label}.lane: expected 0 or 1 when specified')
    if final and not items: err('items: final render has no product items')
    # Same greedy deterministic lane assignment as template: NEVER shift at.
    free = [0.0, 0.0]
    for at, i, item in sorted(valid_items, key=lambda t: (t[0], t[1])):
        requested = item.get('lane')
        if requested not in (0,1) or isinstance(requested, bool): requested = None
        available = [lane for lane in range(2) if free[lane] <= at + 1e-9]
        lane = requested if requested is not None else (available[0] if available else min(range(2), key=lambda j: free[j]))
        if free[lane] > at + 1e-9:
            err(f'items[{i}] {item.get("name")!r}: popup lane {lane} overlaps until {free[lane]:.3f}s (starts {at:.3f}s); revise layout or pacing, do not silently delay')
        free[lane] = max(free[lane], at + entrance)
    captions = data.get('captions')
    if not isinstance(captions, list): err('captions: expected array'); captions = []
    prev = None
    valid_captions = []
    for i, cue in enumerate(captions):
        label = f'captions[{i}]'
        if not isinstance(cue, dict): err(f'{label}: expected object'); continue
        start, end = cue.get('start'), cue.get('end')
        if not number(start) or not number(end) or start < 0 or end <= start or end > duration + 1e-6:
            err(f'{label}: expected 0 <= start < end <= durationSeconds'); continue
        if not isinstance(cue.get('text'), str) or not cue['text'].strip(): err(f'{label}.text: required non-empty string')
        if prev and start < prev[1] - 1e-9: err(f'{label}: overlaps or is out of order relative to captions[{prev[0]}]')
        prev = (i, end)
        valid_captions.append((start,end,i))
    # Vertical caption-region / occupied ranking-row intersection. User must
    # visually inspect horizontal geometry too; labels and lines may overlap.
    if ids and all(number(layout.get(k)) for k in ('boardTop','boardBottom','captionTop','captionHeight')) and layout['boardBottom'] > layout['boardTop']:
        h = (layout['boardBottom'] - layout['boardTop']) / len(rows)
        caption_lo, caption_hi = layout['captionTop'], layout['captionTop'] + layout['captionHeight']
        for at, i, item in valid_items:
            if item.get('rowId') not in ids: continue
            idx = ids.index(item['rowId'])
            top = layout['boardTop'] + idx*h; bottom = top+h
            if caption_lo < bottom and caption_hi > top:
                overlaps = [cidx for start,end,cidx in valid_captions if end > at + entrance and start < duration]
                if overlaps:
                    err(f'items[{i}] {item.get("name")!r}: settled row {item["rowId"]!r} intersects caption area during caption(s) {overlaps[:5]}; move caption area or change layout')
    if source and probe:
        ffprobe = shutil.which('ffprobe')
        if not ffprobe: warn('ffprobe unavailable; manually inspect source duration, video/audio streams and geometry')
        else:
            try:
                cmd = [ffprobe,'-v','error','-show_entries','format=duration:stream=codec_type,width,height','-of','json',str(source)]
                result = subprocess.run(cmd,capture_output=True,text=True,timeout=30,check=True)
                meta = json.loads(result.stdout)
                streams = meta.get('streams',[])
                if not any(s.get('codec_type') == 'video' for s in streams): err('video: file has no video stream')
                if not any(s.get('codec_type') == 'audio' for s in streams): warn('video has no audio stream; confirm this is intentional')
                try:
                    sec = float(meta.get('format',{}).get('duration',0))
                    if duration and sec and abs(sec-duration) > max(.1,1/(data.get('fps') or 30)):
                        warn(f'config duration {duration:.3f}s differs from source {sec:.3f}s; inspect truncation or black tail')
                except (TypeError,ValueError): warn('cannot read source duration via ffprobe')
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc: err(f'cannot probe source video: {exc}')
    return errors, warnings


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path, help='path to public/config.json')
    parser.add_argument('--final', action='store_true', help='require actual source video and non-empty item list')
    parser.add_argument('--no-probe', action='store_true', help='skip optional ffprobe source inspection')
    args=parser.parse_args(argv)
    try:
        data=json.loads(args.config.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f'ERROR: cannot read config: {exc}', file=sys.stderr); return 2
    errors,warnings=validate(data,args.config.parent,final=args.final,probe=not args.no_probe)
    for msg in warnings: print('WARNING:',msg)
    for msg in errors: print('ERROR:',msg,file=sys.stderr)
    if errors:
        print(f'FAILED: {len(errors)} error(s), {len(warnings)} warning(s).',file=sys.stderr); return 1
    print(f'PASS: config checks completed with {len(warnings)} warning(s); still review timing, content, logo fidelity and frames.')
    return 0


if __name__ == '__main__': sys.exit(main())
