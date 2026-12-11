#!/usr/bin/env python3
"""Split an exact 2x2 square image into four equally sized PNGs.

Single-image assets must be used directly. Inspect the four cells visually first:
blank cells, uneven visual panels, or subjects crossing cell boundaries are not
acceptable, and cannot be detected reliably by this script.
"""
import argparse
import re
import sys
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='square raster image with exactly four populated equal quadrants')
    parser.add_argument('--out-dir', required=True, type=Path, help='destination directory')
    parser.add_argument('--names', required=True, nargs=4, metavar=('TOP_LEFT', 'TOP_RIGHT', 'BOTTOM_LEFT', 'BOTTOM_RIGHT'), help='four unique safe output names without extension')
    args = parser.parse_args(argv)
    if len(set(n.casefold() for n in args.names)) != 4:
        parser.error('output names must be unique (case-insensitively)')
    for name in args.names:
        if not re.fullmatch(r'[A-Za-z0-9_\-]+', name):
            parser.error(f'unsafe output name: {name!r}; use letters, numbers, _ or -')
    if not args.source.is_file():
        parser.error(f'input image does not exist: {args.source}')
    if args.out_dir.exists() and not args.out_dir.is_dir():
        parser.error(f'destination is not a directory: {args.out_dir}')
    paths = [args.out_dir / (name + '.png') for name in args.names]
    if any(p.exists() for p in paths):
        parser.error('refusing to overwrite existing output(s): ' + ', '.join(str(p) for p in paths if p.exists()))
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
    except ImportError:
        print('Pillow is required. Install it in your Python environment with: python -m pip install Pillow', file=sys.stderr)
        return 2
    try:
        with Image.open(args.source) as raw:
            image = ImageOps.exif_transpose(raw)
            image.load()
            w, h = image.size
            if w != h or w % 2 != 0 or h % 2 != 0:
                parser.error(f'four-grid input must be square and have even pixel dimensions, got {w}x{h}')
            x, y = w // 2, h // 2
            boxes = [(0, 0, x, y), (x, 0, w, y), (0, y, x, h), (x, y, w, h)]
            args.out_dir.mkdir(parents=True, exist_ok=True)
            for path, box in zip(paths, boxes):
                image.crop(box).save(path, format='PNG')
                print(path)
    except (OSError, UnidentifiedImageError) as exc:
        print(f'Cannot read or write image: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
