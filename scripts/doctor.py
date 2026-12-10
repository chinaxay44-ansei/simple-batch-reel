#!/usr/bin/env python3
"""Read-only dependency and skill-completeness checks; no model downloads."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workdir', type=Path, help='Preferred project/cache location, normally on D/E')
    args = p.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    commands = {x: shutil.which(x) for x in ('python', 'ffmpeg', 'ffprobe', 'curl', 'node', 'npm')}
    packages = {'Pillow': importlib.util.find_spec('PIL') is not None, 'fonttools': importlib.util.find_spec('fontTools') is not None}
    files = {x: (root / x).is_file() for x in ('SKILL.md', 'styles/index.json', 'template/package.json', 'template/src/index.ts', 'template/render.mjs', 'assets/fonts/regular.ttf', 'assets/fonts/bold.ttf', 'scripts/transcribe_video.py', 'scripts/media_assets.py')}
    output = {'pythonVersion': sys.version.split()[0], 'commands': commands, 'packages': packages, 'skillFiles': files, 'apiEnvironmentPresent': {x: bool(os.environ.get(x)) for x in ('GROQ_API_KEY', 'DEEPGRAM_API_KEY', 'PIXABAY_API_KEY', 'RUNNINGHUB_API_KEY')}}
    if args.workdir:
        work = args.workdir.expanduser().resolve()
        ancestor = work
        while not ancestor.exists() and ancestor.parent != ancestor:
            ancestor = ancestor.parent
        usage = shutil.disk_usage(ancestor)
        output['workdir'] = {'path': str(work), 'existingAncestor': str(ancestor), 'freeGiB': round(usage.free / 1024**3, 2), 'writableAncestor': os.access(ancestor, os.W_OK)}
    output['ready'] = sys.version_info >= (3, 10) and all(commands.values()) and all(packages.values()) and all(files.values())
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output['ready'] else 1


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
