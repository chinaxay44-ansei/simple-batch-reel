#!/usr/bin/env python3
"""Convert UTF-8/UTF-8 BOM SRT subtitles to template captions JSON.

Preserves each caption's text and timing. Does not perform speech recognition,
translation or correction; review the source separately against the audio.
"""
import argparse
import json
import re
import sys
from pathlib import Path

TIME = re.compile(r'^(\d{2,}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2,}):(\d{2}):(\d{2}),(\d{3})$')


def seconds(parts):
    h, m, s, ms = map(int, parts)
    if m >= 60 or s >= 60:
        raise ValueError('minute and second must be below 60')
    return round(h * 3600 + m * 60 + s + ms / 1000, 3)


def parse_srt(data):
    text = data.replace('\r\n', '\n').replace('\r', '\n').strip('\n')
    if not text.strip():
        raise ValueError('file is empty')
    blocks = re.split(r'\n[ \t]*\n', text)
    result = []
    for no, block in enumerate(blocks, 1):
        lines = block.split('\n')
        if len(lines) < 3 or not re.fullmatch(r'\d+', lines[0].strip()):
            raise ValueError(f'block {no}: expected numeric sequence, time line and subtitle text')
        match = TIME.fullmatch(lines[1].strip())
        if not match:
            raise ValueError(f'block {no}: invalid time line (expected HH:MM:SS,mmm --> HH:MM:SS,mmm)')
        try:
            start, end = seconds(match.groups()[:4]), seconds(match.groups()[4:])
        except ValueError as exc:
            raise ValueError(f'block {no}: {exc}') from exc
        if end <= start:
            raise ValueError(f'block {no}: end must be later than start')
        caption = '\n'.join(lines[2:])
        if not caption.strip():
            raise ValueError(f'block {no}: subtitle text is empty')
        result.append({'start': start, 'end': end, 'text': caption})
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--output', type=Path, required=True, help='new JSON file, never overwrites')
    args = p.parse_args(argv)
    if not args.source.is_file():
        p.error(f'input does not exist: {args.source}')
    if args.output.resolve() == args.source.resolve() or args.output.exists():
        p.error(f'refusing to overwrite: {args.output}')
    try:
        cues = parse_srt(args.source.read_text(encoding='utf-8-sig'))
        with args.output.open('x', encoding='utf-8', newline='\n') as out:
            json.dump(cues, out, ensure_ascii=False, indent=2)
            out.write('\n')
        for i in range(1, len(cues)):
            if cues[i]['start'] < cues[i-1]['end']:
                print(f'Warning: captions {i} and {i+1} overlap or are out of order; review them.', file=sys.stderr)
        print(f'Wrote {len(cues)} captions to {args.output}')
        return 0
    except (UnicodeError, OSError, ValueError) as exc:
        print(f'Cannot convert subtitles: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
