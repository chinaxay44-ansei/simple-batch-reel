#!/usr/bin/env python3
"""Prepare a new portable reel project from reviewed captions and a local plan."""
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata
import uuid

SKILL = Path(__file__).resolve().parent.parent
VERSION = 1
IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif'}
KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')


class PrepareError(ValueError):
    pass


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise PrepareError(f'Cannot read JSON {path}: {exc}') from None


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def number(value, label, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PrepareError(f'{label} must be a finite number.')
    if minimum is not None and value < minimum:
        raise PrepareError(f'{label} must be >= {minimum}.')
    if maximum is not None and value > maximum:
        raise PrepareError(f'{label} must be <= {maximum}.')
    return value


def text(value, label, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise PrepareError(f'{label} must be a nonempty string.')
    if any(c == '\ufffd' or (unicodedata.category(c) == 'Cc' and c not in '\n\t') for c in value):
        raise PrepareError(f'{label} has replacement/control characters; inspect its encoding.')
    return value


def norm(value):
    return ' '.join(value.split())


def srt_time(seconds):
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}'


def captions_srt(cues):
    return '\n'.join(f'{i}\n{srt_time(c["start"])} --> {srt_time(c["end"])}\n{c["text"]}\n' for i, c in enumerate(cues, 1))


def local_file(value, base, label):
    if not isinstance(value, str) or not value or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*://', value):
        raise PrepareError(f'{label} must be a local file path.')
    p = Path(value).expanduser()
    p = (base / p).resolve() if not p.is_absolute() else p.resolve()
    if not p.is_file() or p.stat().st_size == 0:
        raise PrepareError(f'{label} file is missing or empty: {p}')
    return p


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def probe(path):
    exe = shutil.which('ffprobe')
    if not exe:
        raise PrepareError('ffprobe is required and must be on PATH.')
    try:
        result = subprocess.run([exe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        if result.returncode:
            raise PrepareError(f'ffprobe could not decode media: {path}')
        data = json.loads(result.stdout)
        duration = float(data.get('format', {}).get('duration', 0))
        if not math.isfinite(duration) or duration <= 0:
            raise PrepareError(f'No positive media duration: {path}')
        return data, duration
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        if isinstance(exc, PrepareError):
            raise
        raise PrepareError(f'Could not probe {path.name}: {type(exc).__name__}') from None


def image_info(path):
    try:
        from PIL import Image
    except ImportError:
        raise PrepareError('Pillow is required: python -m pip install -r scripts/requirements.txt') from None
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            alpha = False
            for i in range(getattr(image, 'n_frames', 1)):
                image.seek(i)
                if image.convert('RGBA').getchannel('A').getextrema()[0] < 255:
                    alpha = True
            return {'width': image.width, 'height': image.height, 'transparent': alpha}
    except (OSError, ValueError, EOFError) as exc:
        raise PrepareError(f'Image decoder rejected {path.name}: {type(exc).__name__}') from None


def validate_captions(wrapper, duration):
    if not isinstance(wrapper, dict) or wrapper.get('reviewed') is not True:
        raise PrepareError('Captions must be an AI-reviewed wrapper {"reviewed": true, "language": "en", "captions": [...]}. Read and correct raw ASR first; raw arrays/ASR output are not accepted.')
    cues = wrapper.get('captions')
    if not isinstance(cues, list) or not cues:
        raise PrepareError('Reviewed captions must contain a nonempty captions array.')
    text(wrapper.get('language'), 'captions.language')
    result, previous, warnings = [], -1.0, []
    for i, cue in enumerate(cues, 1):
        if not isinstance(cue, dict):
            raise PrepareError(f'Caption {i} must be an object.')
        a = number(cue.get('start'), f'Caption {i}.start', 0, duration)
        b = number(cue.get('end'), f'Caption {i}.end', 0, duration + .001)
        if b <= a or a + .000001 < previous:
            raise PrepareError(f'Caption {i}: require start < end, ordered cues, and no cue overlap.')
        if round(b * 1000) <= round(a * 1000):
            raise PrepareError(f'Caption {i}: duration is too short to represent in a millisecond SRT; review its timing.')
        line = text(cue.get('text'), f'Caption {i}.text')
        item = {'text': line, 'start': a, 'end': min(b, duration)}
        if 'words' in cue:
            words = cue['words']
            if not isinstance(words, list) or not words:
                raise PrepareError(f'Caption {i}.words must be nonempty or omitted.')
            clean = []
            last_start = a
            for j, word in enumerate(words, 1):
                if not isinstance(word, dict):
                    raise PrepareError(f'Caption {i} word {j} must be an object.')
                wa = number(word.get('start'), f'Caption {i} word {j}.start', a - .001, b)
                wb = number(word.get('end'), f'Caption {i} word {j}.end', a, b + .001)
                if wb <= wa:
                    raise PrepareError(f'Caption {i} word {j}: require start < end.')
                if wa < last_start:
                    if last_start - wa > .5:
                        raise PrepareError(f'Caption {i}: word timing rolls back by more than 0.5s; review ASR alignment.')
                    warnings.append(f'Caption {i}: preserved small provider word-time rollback; no synthetic timing was added.')
                last_start = wa
                clean.append({'text': text(word.get('text'), f'Caption {i} word {j}.text'), 'start': wa, 'end': wb})
            if norm(' '.join(w['text'] for w in clean)) != norm(line):
                raise PrepareError(f'Caption {i}: words do not match the corrected text. Update words too, or omit words for a sentence-level correction.')
            item['words'] = clean
        result.append(item)
        previous = b
    return result, list(dict.fromkeys(warnings))


def load_style(style_id, overrides):
    index = read_json(SKILL / 'styles' / 'index.json')
    rows = index.get('styles', []) if isinstance(index, dict) else []
    entry = next((x for x in rows if isinstance(x, dict) and x.get('id') == style_id), None)
    if not entry:
        raise PrepareError(f'Unknown style {style_id!r}. Available: {", ".join(str(x.get("id")) for x in rows if isinstance(x, dict))}')
    style_root = (SKILL / 'styles').resolve()
    path = (style_root / str(entry.get('file', ''))).resolve()
    if not path.is_relative_to(style_root) or not path.is_file():
        raise PrepareError('The style registry points outside styles/ or to a missing preset.')
    preset = read_json(path)
    if not isinstance(preset, dict) or preset.get('id') != style_id or not isinstance(preset.get('tokens'), dict):
        raise PrepareError('Style preset must have matching id, renderer, and tokens.')
    text(preset.get('renderer'), 'style.renderer')
    if not isinstance(overrides, dict):
        raise PrepareError('tokenOverrides must be an object.')
    unknown = set(overrides) - set(preset['tokens'])
    if unknown:
        raise PrepareError(f'Unknown tokenOverrides: {", ".join(sorted(unknown))}')
    tokens = deepcopy(preset['tokens'])
    for key, value in overrides.items():
        if isinstance(tokens[key], (int, float)) and not isinstance(tokens[key], bool):
            number(value, f'tokenOverrides.{key}')
        elif isinstance(tokens[key], str):
            text(value, f'tokenOverrides.{key}', allow_empty=True)
        else:
            raise PrepareError(f'Unsupported style token type: {key}')
        tokens[key] = value
    return {'id': style_id, 'renderer': preset['renderer'], 'tokens': tokens}, path


def validate_font(path, characters):
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        raise PrepareError('fonttools is required: python -m pip install -r scripts/requirements.txt') from None
    try:
        with TTFont(path, lazy=True) as font:
            cmap = font.getBestCmap() or {}
            missing = [c for c in sorted(characters) if ord(c) not in cmap]
    except Exception as exc:
        raise PrepareError(f'Could not read font {path.name}: {type(exc).__name__}') from None
    if missing:
        sample = ' '.join(f'{c}(U+{ord(c):04X})' for c in missing[:20])
        raise PrepareError(f'Font {path.name} lacks required characters: {sample}. Supply matching local regular/bold fonts through plan.font; do not substitute broken glyphs.')


def default_project_path(video):
    video = Path(video).expanduser().resolve()
    return video.parent / f'{video.stem}_包装'


def prepare(video, captions, plan, out=None):
    video = Path(video).expanduser().resolve()
    captions = Path(captions).expanduser().resolve()
    plan = Path(plan).expanduser().resolve()
    out = Path(out).expanduser().resolve() if out is not None else default_project_path(video)
    if out.exists():
        raise PrepareError(f'Output already exists: {out}. Choose a new project directory; existing work is never overwritten.')
    video = local_file(str(video), Path.cwd(), 'video')
    config = read_json(plan)
    if not isinstance(config, dict):
        raise PrepareError('Plan must be a JSON object.')
    meta, duration = probe(video)
    if not any(s.get('codec_type') == 'video' for s in meta.get('streams', [])):
        raise PrepareError('Input must have a video stream.')
    if not any(s.get('codec_type') == 'audio' for s in meta.get('streams', [])):
        raise PrepareError('The speaker video has no audio stream.')
    wrapper = read_json(captions)
    cues, warnings = validate_captions(wrapper, duration)
    fps = number(config.get('fps', 25), 'fps', 1, 60)
    if int(fps) != fps:
        raise PrepareError('fps must be an integer, for example 25 or 30.')
    fps = int(fps)
    output_name = config.get('outputName', f'{video.stem}_包装后')
    if not isinstance(output_name, str) or not output_name.strip() or len(output_name) > 120 or re.search(r'[<>:"/\\|?*\x00-\x1f]', output_name) or output_name.endswith(('.', ' ')) or output_name in {'.', '..'} or re.match(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)', output_name, re.I):
        raise PrepareError('outputName must be a portable filename stem without path separators or reserved filename characters.')
    style, style_path = load_style(config.get('style', 'clean-list'), config.get('tokenOverrides', {}))
    language = text(config.get('language', wrapper['language']), 'language')
    direction = config.get('direction', 'ltr')
    if direction not in {'ltr', 'rtl'}:
        raise PrepareError('direction must be ltr or rtl.')
    status = config.get('status', 'draft')
    if status not in {'draft', 'ready'}:
        raise PrepareError('status must be draft or ready.')
    speaker = config.get('speaker', {})
    if not isinstance(speaker, dict):
        raise PrepareError('speaker must be an object with optional scale/x/y.')
    scale = number(speaker.get('scale', 1), 'speaker.scale', .01)
    sx, sy = (number(speaker.get(k, 0), f'speaker.{k}') for k in ('x', 'y'))
    project = {
        'schemaVersion': 1, 'status': status, 'style': style, 'durationSeconds': duration,
        'fps': fps, 'language': language, 'direction': direction,
        'title': text(config.get('title'), 'title'), 'subline': text(config.get('subline', ''), 'subline', True),
        'speaker': {'src': 'assets/input/speaker' + video.suffix.lower(), 'scale': scale, 'x': sx, 'y': sy},
        'captions': cues, 'outputName': output_name,
    }
    cover = config.get('cover', {})
    if not isinstance(cover, dict):
        raise PrepareError('cover must be an object with optional timeSeconds and title.')
    cover_time = number(cover.get('timeSeconds', min(duration * .5, max(0, duration - 1 / fps))), 'cover.timeSeconds', 0)
    if cover_time > duration:
        raise PrepareError(f'cover.timeSeconds must be within the video duration (<= {duration:.3f}s).')
    cover_title = text(cover.get('title', project['title']), 'cover.title')
    project['cover'] = {'timeSeconds': cover_time, 'title': cover_title}
    assets = config.get('assets', {})
    if not isinstance(assets, dict) or any(not isinstance(k, str) or not KEY.fullmatch(k) for k in assets):
        raise PrepareError('assets must map simple alphanumeric/hyphen/underscore keys to local files.')
    if len({k.lower() for k in assets}) != len(assets):
        raise PrepareError('Asset keys must be unique ignoring case for portable filesystems.')
    copied = {}
    asset_facts = {}

    def asset(key, role, segment=None):
        if not isinstance(key, str) or key not in assets:
            raise PrepareError(f'{role}.src must name a key in plan.assets; got {key!r}.')
        path = local_file(assets[key], plan.parent, f'asset {key}')
        suffix = path.suffix.lower()
        if role in {'image', 'sticker', 'emoji'}:
            if suffix not in IMAGE_SUFFIXES:
                raise PrepareError(f'{role} asset {key} needs a supported raster image: {sorted(IMAGE_SUFFIXES)}')
            info = image_info(path)
            if role == 'sticker' and not info['transparent']:
                raise PrepareError(f'Sticker {key} has no transparent pixels. Generate a transparent asset instead of using an opaque image.')
        else:
            data, media_duration = probe(path)
            stream = 'audio' if role == 'sound' else 'video'
            if not any(s.get('codec_type') == stream for s in data.get('streams', [])):
                raise PrepareError(f'{role} asset {key} has no {stream} stream.')
            info = {'durationSeconds': media_duration, 'stream': stream}
            if role == 'video' and segment:
                required = segment.get('trim', 0) + segment['end'] - segment['start']
                if required > media_duration + 1 / fps:
                    raise PrepareError(f'Video asset {key} is too short for its insert: need {required:.3f}s including trim; have {media_duration:.3f}s.')
        dst = f'assets/media/{key}{suffix}'
        copied[dst] = path
        asset_facts[dst] = {'sha256': sha256(path), **info}
        return dst

    if style['renderer'] == 'editorial-split':
        editorial = config.get('editorial')
        if not isinstance(editorial, dict):
            raise PrepareError('editorial-split requires an editorial object with headSrc and sections.')
        head_key = editorial.get('headSrc')
        if not isinstance(head_key, str) or head_key not in assets:
            raise PrepareError('editorial.headSrc must name the transparent video in plan.assets.')
        head_path = local_file(assets[head_key], plan.parent, 'editorial.headSrc')
        head_meta, head_duration = probe(head_path)
        head_stream = next((s for s in head_meta.get('streams', []) if s.get('codec_type') == 'video'), None)
        source_stream = next(s for s in meta['streams'] if s.get('codec_type') == 'video')
        if (head_path.suffix.lower() != '.webm' or not head_stream or head_stream.get('codec_name') != 'vp9'
                or str(head_stream.get('tags', {}).get('alpha_mode', '')) != '1'):
            raise PrepareError('editorial.headSrc must be a VP9 WebM with an alpha channel (alpha_mode=1).')
        if (head_stream.get('width'), head_stream.get('height')) != (source_stream.get('width'), source_stream.get('height')):
            raise PrepareError('editorial.headSrc must have the same dimensions as the source video.')
        def stream_rate(stream):
            for key in ('avg_frame_rate', 'r_frame_rate'):
                try:
                    rate = Fraction(stream.get(key, ''))
                    if rate > 0:
                        return rate
                except (TypeError, ValueError, ZeroDivisionError):
                    pass
            raise PrepareError('Cannot read source or editorial.headSrc frame rate; inspect both files.')
        source_rate, head_rate = stream_rate(source_stream), stream_rate(head_stream)
        if source_rate <= 0 or head_rate != source_rate:
            raise PrepareError('editorial.headSrc must have the same frame rate as the source video.')
        if abs(head_duration - duration) > max(.1, 2 / float(source_rate)):
            raise PrepareError('editorial.headSrc duration must match the source video; keep the same start time.')
        section_rows = editorial.get('sections')
        if not isinstance(section_rows, list) or not section_rows or any(not isinstance(row, dict) for row in section_rows):
            raise PrepareError('editorial.sections must be a nonempty array of objects.')
        sections = []
        for i, row in enumerate(section_rows):
            label = f'editorial.sections[{i}]'
            item = {'at': number(row.get('at'), f'{label}.at', 0, duration), 'title': text(row.get('title'), f'{label}.title')}
            if 'subline' in row:
                item['subline'] = text(row['subline'], f'{label}.subline', True)
            if 'dark' in row:
                if not isinstance(row['dark'], bool):
                    raise PrepareError(f'{label}.dark must be a boolean.')
                item['dark'] = row['dark']
            sections.append(item)
        if sections[0]['at'] != 0 or any(a['at'] >= b['at'] for a, b in zip(sections, sections[1:])) or sections[-1]['at'] >= duration:
            raise PrepareError('editorial.sections must start at 0 and be strictly ordered before the video ends.')
        project['editorial'] = {'headSrc': asset(head_key, 'video'), 'sections': sections}
        outro = editorial.get('outro')
        if outro is not None:
            if not isinstance(outro, dict):
                raise PrepareError('editorial.outro must be an object.')
            item = {'at': number(outro.get('at'), 'editorial.outro.at', 0, duration), 'title': text(outro.get('title'), 'editorial.outro.title')}
            if item['at'] >= duration:
                raise PrepareError('editorial.outro.at must be before the video ends.')
            for key in ('eyebrow', 'subline'):
                if key in outro:
                    item[key] = text(outro[key], f'editorial.outro.{key}', True)
            project['editorial']['outro'] = item
    elif 'editorial' in config:
        raise PrepareError('editorial is only supported by the editorial-split renderer.')

    def rows(key):
        value = config.get(key, [])
        if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
            raise PrepareError(f'{key} must be an array of objects.')
        return value

    def bounds(row, label):
        start = number(row.get('start'), f'{label}.start', 0, duration)
        end = number(row.get('end'), f'{label}.end', 0, duration + .001)
        if start >= end:
            raise PrepareError(f'{label} requires start < end.')
        return start, min(end, duration)

    keywords = config.get('keywords', [])
    if not isinstance(keywords, list):
        raise PrepareError('keywords must be an array of strings.')
    project['keywords'] = [text(x, 'keyword') for x in keywords]
    project['list'] = []
    for i, row in enumerate(rows('list')):
        project['list'].append({'at': number(row.get('at'), f'list[{i}].at', 0, duration), 'text': text(row.get('text'), f'list[{i}].text')})
    project['headlineChanges'] = []
    for i, row in enumerate(rows('headlineChanges')):
        item = {'at': number(row.get('at'), f'headlineChanges[{i}].at', 0, duration), 'title': text(row.get('title'), f'headlineChanges[{i}].title')}
        if 'subline' in row:
            item['subline'] = text(row['subline'], 'headlineChanges.subline', True)
        project['headlineChanges'].append(item)
    for key in ('list', 'headlineChanges'):
        if any(b['at'] < a['at'] for a, b in zip(project[key], project[key][1:])):
            raise PrepareError(f'{key} must be ordered by at.')
    if style['renderer'] == 'closeup-mint' and (project['list'] or project['headlineChanges']):
        raise PrepareError('closeup-mint uses one opening title and no numbered list; omit list and headlineChanges.')
    if style['renderer'] == 'news-banner' and (project['list'] or project['headlineChanges']):
        raise PrepareError('news-banner does not support list or headlineChanges; omit those fields.')
    if style['renderer'] == 'editorial-split' and (project['list'] or project['headlineChanges'] or config.get('inserts') or config.get('emojis')):
        raise PrepareError('editorial-split does not support list, headlineChanges, inserts, or emojis; omit those fields.')
    project['inserts'] = []
    for i, row in enumerate(rows('inserts')):
        label = f'inserts[{i}]'
        start, end = bounds(row, label)
        kind = row.get('kind')
        if kind not in {'image', 'video', 'sticker', 'tiles', 'card', 'document'}:
            raise PrepareError(f'{label}.kind must be image, video, sticker, tiles, card, or document.')
        item = {'kind': kind, 'start': start, 'end': end}
        for key in ('x', 'y', 'width', 'height', 'trim'):
            if key in row:
                item[key] = number(row[key], f'{label}.{key}', .01 if key in {'width', 'height'} else 0 if key == 'trim' else None)
        if 'fit' in row:
            if row['fit'] not in {'contain', 'cover'}:
                raise PrepareError(f'{label}.fit must be contain or cover.')
            item['fit'] = row['fit']
        if 'motion' in row:
            if row['motion'] not in {'kenburns', 'static'} or kind != 'image':
                raise PrepareError(f'{label}.motion must be kenburns or static, and only applies to image inserts.')
            item['motion'] = row['motion']
        if kind in {'image', 'video', 'sticker'}:
            item['src'] = asset(row.get('src'), kind, item)
        elif kind == 'tiles':
            tiles = row.get('tiles')
            if not isinstance(tiles, list) or not tiles or any(not isinstance(x, dict) for x in tiles):
                raise PrepareError(f'{label}.tiles must be a nonempty array of text/color objects.')
            item['tiles'] = []
            for tile in tiles:
                t = {'text': text(tile.get('text'), f'{label}.tiles.text')}
                if 'color' in tile:
                    t['color'] = text(tile['color'], f'{label}.tiles.color')
                item['tiles'].append(t)
        else:
            for key in ('eyebrow', 'text', 'suffix'):
                if key in row:
                    item[key] = text(row[key], f'{label}.{key}', True)
            phases = row.get('phases', [])
            if not isinstance(phases, list) or any(not isinstance(x, dict) for x in phases):
                raise PrepareError(f'{label}.phases must be an array of objects.')
            if phases:
                item['phases'] = []
                for phase in phases:
                    p = {'at': number(phase.get('at'), f'{label}.phases.at', start, end), 'text': text(phase.get('text'), f'{label}.phases.text')}
                    for key in ('eyebrow', 'suffix'):
                        if key in phase:
                            p[key] = text(phase[key], f'{label}.phases.{key}', True)
                    item['phases'].append(p)
                if any(b['at'] < a['at'] for a, b in zip(item['phases'], item['phases'][1:])):
                    raise PrepareError(f'{label}.phases must be ordered by at.')
            if not item.get('text') and (not phases or phases[0]['at'] > start):
                raise PrepareError(f'{label} needs text or an initial phase at its start.')
        project['inserts'].append(item)
    project['emojis'] = []
    for i, row in enumerate(rows('emojis')):
        label = f'emojis[{i}]'
        start, end = bounds(row, label)
        item = {'src': asset(row.get('src'), 'emoji'), 'start': start, 'end': end, 'x': number(row.get('x'), label + '.x'), 'y': number(row.get('y'), label + '.y')}
        if 'size' in row:
            item['size'] = number(row['size'], label + '.size', 1)
        project['emojis'].append(item)
    project['sounds'] = []
    for i, row in enumerate(rows('sounds')):
        label = f'sounds[{i}]'
        project['sounds'].append({'src': asset(row.get('src'), 'sound'), 'start': number(row.get('start'), label + '.start', 0, duration), 'volume': number(row.get('volume', .14), label + '.volume', 0, 1)})
    music = config.get('music')
    if music is not None:
        if not isinstance(music, dict):
            raise PrepareError('music must be an object: {"src": asset key, "volume", "duck", ...}.')
        item = {'src': asset(music.get('src'), 'sound')}
        for key, lo, hi in (('volume', 0, .6), ('duck', 0, .7), ('fadeIn', 0, 10), ('fadeOut', 0, 10), ('trimBefore', 0, None)):
            if key in music:
                item[key] = number(music[key], f'music.{key}', lo, hi)
        if 'loop' in music:
            if not isinstance(music['loop'], bool):
                raise PrepareError('music.loop must be true or false.')
            item['loop'] = music['loop']
        project['music'] = item
    camera = speaker.get('camera')
    if camera is not None:
        if style['renderer'] == 'editorial-split':
            raise PrepareError('speaker.camera is not supported by editorial-split (its two video layers must stay aligned).')
        if not isinstance(camera, dict):
            raise PrepareError('speaker.camera must be an object.')
        cam = {}
        if 'punch' in camera:
            if camera['punch'] not in {'auto', 'off'}:
                raise PrepareError('speaker.camera.punch must be auto or off.')
            cam['punch'] = camera['punch']
        for key, lo, hi in (('punchScale', 1, 1.25), ('drift', 0, .1), ('minHold', 1, 30), ('vignette', 0, 1)):
            if key in camera:
                cam[key] = number(camera[key], f'speaker.camera.{key}', lo, hi)
        if 'grade' in camera:
            if camera['grade'] not in {'none', 'clean', 'warm', 'cinematic'}:
                raise PrepareError('speaker.camera.grade must be none, clean, warm, or cinematic.')
            cam['grade'] = camera['grade']
        project['speaker']['camera'] = cam

    fonts = config.get('font')
    if fonts is None:
        if style['renderer'] == 'editorial-split':
            regular = local_file(str(SKILL / 'assets/fonts/editorial/regular.ttf'), SKILL, 'default editorial regular font')
            font_sources = {'regular': regular, 'bold': regular, 'italic': local_file(str(SKILL / 'assets/fonts/editorial/italic.ttf'), SKILL, 'default editorial italic font')}
        else:
            font_sources = {k: local_file(str(SKILL / 'assets/fonts' / f'{k}.ttf'), SKILL, f'default {k} font') for k in ('regular', 'bold')}
    elif isinstance(fonts, dict) and {'regular', 'bold'} <= set(fonts) <= {'regular', 'bold', 'italic'}:
        if style['renderer'] == 'editorial-split' and 'italic' not in fonts:
            raise PrepareError('editorial-split custom font requires regular, bold, and italic local font paths.')
        font_sources = {k: local_file(v, plan.parent, f'font.{k}') for k, v in fonts.items()}
    else:
        raise PrepareError('font must provide regular and bold local font paths, and optionally italic.')
    content = []

    def collect(value):
        if isinstance(value, dict):
            for key, value in value.items():
                if key in {'title', 'subline', 'text', 'eyebrow', 'suffix'} and isinstance(value, str):
                    content.append(value)
                elif isinstance(value, (dict, list)):
                    collect(value)
        elif isinstance(value, list):
            for value in value:
                collect(value)

    collect({key: project[key] for key in ('title', 'subline', 'cover', 'captions', 'list', 'headlineChanges', 'inserts')})
    if 'editorial' in project:
        collect(project['editorial'])
    if style['renderer'] == 'closeup-mint':
        content.extend(c['text'].upper() for c in project['captions'])
    if style['renderer'] == 'news-banner':
        content.append(project['title'].upper())
    if project['list']:
        content.append(''.join(str(i + 1) + '.' for i in range(len(project['list']))))
    characters = {c for c in ''.join(content) if not c.isspace() and unicodedata.category(c) != 'Cf' and not 0xfe00 <= ord(c) <= 0xfe0f}
    project['font'] = {}
    for key, path in font_sources.items():
        if path.suffix.lower() not in {'.ttf', '.otf', '.woff', '.woff2'}:
            raise PrepareError(f'font.{key} must be TTF, OTF, WOFF, or WOFF2.')
        validate_font(path, characters)
        project['font'][key] = f'assets/fonts/{key}{path.suffix.lower()}'

    template = SKILL / 'template'
    if not (template / 'package.json').is_file() or not (template / 'src').is_dir():
        raise PrepareError('Skill template/ is incomplete; package.json and src/ are required.')
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.parent / f'.{out.name}.prepare-{uuid.uuid4().hex}'
    try:
        shutil.copytree(template, temp, ignore=shutil.ignore_patterns('node_modules', '.cache', '.remotion', 'out', 'build', '__pycache__'))
        def copy_to(src, relative):
            dest = temp / 'public' / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        copy_to(video, project['speaker']['src'])
        for dst, src in copied.items():
            copy_to(src, dst)
        for key, src in font_sources.items():
            copy_to(src, project['font'][key])
        write_json(temp / 'project.json', project)
        write_json(temp / 'reviewed-captions.json', {'reviewed': True, 'language': language, 'captions': cues})
        (temp / 'captions.srt').write_text(captions_srt(cues), encoding='utf-8')
        write_json(temp / 'preparation.json', {'toolVersion': VERSION, 'inputSha256': sha256(video), 'captionsSha256': sha256(captions), 'planSha256': sha256(plan), 'styleSha256': sha256(style_path), 'assets': asset_facts, 'warnings': warnings, 'status': 'prepared_' + status})
        if out.exists():
            raise PrepareError(f'Output appeared during preparation: {out}; refusing to replace it.')
        temp.rename(out)
    except Exception:
        resolved = temp.resolve()
        if resolved.parent == out.parent.resolve() and resolved.name.startswith(f'.{out.name}.prepare-') and resolved.is_dir():
            shutil.rmtree(resolved)
        raise
    return {'status': 'prepared', 'project': str(out), 'durationSeconds': duration, 'captionCount': len(cues), 'style': style['id'], 'warnings': warnings}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', required=True, type=Path)
    parser.add_argument('--captions', required=True, type=Path)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--out', type=Path, help='Project directory (default: beside the video, named <video>_包装)')
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.video, args.captions, args.plan, args.out), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except (PrepareError, OSError, ValueError) as exc:
        print(json.dumps({'status': 'error', 'message': str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
