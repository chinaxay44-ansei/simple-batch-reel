"""Label extracted frames and make contact sheets without distorting their aspect ratio."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps


def make_sheets(files, output_dir, timestamps=None, columns=7, rows=6, prefix='contact'):
    if not files:
        raise ValueError('No frames matched.')
    if columns < 1 or rows < 1:
        raise ValueError('Columns and rows must be positive.')
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    cell_w, cell_h = 216, 410
    page_size = columns * rows
    outputs = []
    for page_start in range(0, len(files), page_size):
        page = files[page_start:page_start + page_size]
        page_rows = math.ceil(len(page) / columns)
        sheet = Image.new('RGB', (columns*cell_w, page_rows*cell_h), '#eeeeee')
        draw = ImageDraw.Draw(sheet)
        for offset, filename in enumerate(page):
            index = page_start + offset
            x, y = offset % columns * cell_w, offset // columns * cell_h
            frame_box = Image.new('RGB', (cell_w, 384), '#151515')
            with Image.open(filename) as source:
                thumb = ImageOps.contain(source.convert('RGB'), (cell_w,384))
                frame_box.paste(thumb, ((cell_w-thumb.width)//2, (384-thumb.height)//2))
            sheet.paste(frame_box, (x, y+26))
            label = f'{timestamps[index]:g}s' if timestamps is not None else f'#{index+1}'
            draw.text((x+8, y+6), label, fill='black')
        output = output_dir / f'{prefix}-{len(outputs)+1:03d}.jpg'
        if output.exists():
            raise FileExistsError(f'Contact sheet already exists: {output}')
        sheet.save(output, quality=92)
        outputs.append(output)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--glob', default='frame-[0-9][0-9][0-9][0-9][0-9].jpg')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--step', type=float, help='Seconds between frames, starting at zero; omit for numbered labels.')
    parser.add_argument('--columns', type=int, default=7)
    parser.add_argument('--rows', type=int, default=6)
    args=parser.parse_args()
    if args.step is not None and args.step <= 0:
        parser.error('--step must be positive.')
    files = sorted(args.folder.glob(args.glob))
    times = [i*args.step for i in range(len(files))] if args.step is not None else None
    for result in make_sheets(files,args.out,times,args.columns,args.rows):
        print(result)


if __name__ == '__main__':
    main()
