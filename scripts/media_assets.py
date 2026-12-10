#!/usr/bin/env python3
"""Candidate search, verified media download, and indexed Noto Emoji retrieval."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

INDEX_URL = "https://googlefonts.github.io/noto-emoji-animation/data/api.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (BreakBoundariesReel/1.0)", "Accept": "*/*"}
RETRY_CODES = {408, 429, 500, 502, 503, 504}
ALLOWED_SUFFIXES = ("pixabay.com", "mixkit.co", "mixkit.imgix.net", "mixkit.co.imgix.net", "fonts.gstatic.com", "googlefonts.github.io")


class AssetError(ValueError):
    pass


def safe_url(url):
    parts = urllib.parse.urlsplit(url)
    query = [(k, "REDACTED" if k.lower() in {"key", "api_key", "apikey", "token", "authorization"} else v)
             for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)]
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), ""))


def _open(request, timeout=30):
    return urllib.request.urlopen(request, timeout=timeout)


def request_bytes(url, headers=None, attempts=3, max_bytes=8 * 1024 * 1024):
    for attempt in range(attempts):
        try:
            with _open(urllib.request.Request(url, headers={**HEADERS, **(headers or {})})) as response:
                if getattr(response, "status", 200) != 200:
                    raise AssetError(f"Unexpected HTTP status {response.status}")
                body = response.read(max_bytes + 1)
                if len(body) > max_bytes:
                    raise AssetError("Response exceeds expected JSON size.")
                return body
        except urllib.error.HTTPError as error:
            error.close()
            if error.code not in RETRY_CODES or attempt == attempts - 1:
                raise AssetError(f"HTTP {error.code}: {safe_url(url)}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if attempt == attempts - 1:
                raise AssetError(f"Network failure for {safe_url(url)}: {type(error).__name__}") from None
        time.sleep(min(2 ** attempt, 4))


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def cached_json(url, cache_file, max_age, headers=None, refresh=False):
    cache_file = Path(cache_file)
    if not refresh and cache_file.exists() and time.time() - cache_file.stat().st_mtime < max_age:
        return json.loads(cache_file.read_text(encoding="utf-8")), True
    try:
        data = json.loads(request_bytes(url, headers))
    except json.JSONDecodeError:
        raise AssetError("Expected JSON but received another response; no cache was written.") from None
    atomic_json(cache_file, data)
    return data, False


def pixabay_search(query, kind, out, per_page=12, refresh=False, cache_dir=None):
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise AssetError("Set PIXABAY_API_KEY in the environment.")
    params = {"q": query, "per_page": per_page, "safesearch": "true", "order": "popular"}
    if kind == "photo":
        params.update(image_type="photo", min_width=1200)
    else:
        params.update(video_type="film")
    identity = json.dumps({"kind": kind, **params}, sort_keys=True, ensure_ascii=False)
    cache_name = hashlib.sha256(identity.encode()).hexdigest() + ".json"
    cache_file = Path(cache_dir or Path(out).parent / ".cache" / "pixabay") / cache_name
    api = "https://pixabay.com/api/" + ("videos/" if kind == "video" else "")
    url = api + "?" + urllib.parse.urlencode({**params, "key": key})
    data, cached = cached_json(url, cache_file, 24 * 3600,
                               {"Accept": "application/json", "Referer": "https://pixabay.com/"}, refresh)
    if not isinstance(data, dict) or not isinstance(data.get("hits"), list):
        raise AssetError("Unexpected Pixabay schema; expected hits array.")
    result = {"provider": "Pixabay", "kind": kind, "query": query,
              "cached": cached, "totalHits": data.get("totalHits"), "hits": data["hits"],
              "selection": "Candidates only. Inspect semantic relevance and real footage before downloading."}
    atomic_json(out, result)
    return {"file": str(out), "count": len(result["hits"]), "cached": cached}


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_media(file):
    file = Path(file)
    if not file.is_file() or file.stat().st_size == 0:
        raise AssetError(f"Empty or missing file: {file.name}")
    with file.open("rb") as stream:
        prefix = stream.read(512).lstrip()
    if prefix.startswith((b"<!DOCTYPE", b"<!doctype", b"<html", b"<HTML")):
        raise AssetError("HTML error page is not a media file.")
    info = {"bytes": file.stat().st_size, "sha256": sha256_file(file)}
    if prefix.startswith(b"{"):
        try:
            data = json.loads(file.read_text(encoding="utf-8-sig"))
        except (UnicodeError, json.JSONDecodeError):
            raise AssetError("Invalid JSON asset.") from None
        if not (isinstance(data, dict) and isinstance(data.get("v"), str)
                and isinstance(data.get("layers"), list) and data.get("w", 0) > 0
                and data.get("h", 0) > 0 and data.get("fr", 0) > 0
                and data.get("op", 0) > data.get("ip", 0)):
            raise AssetError("JSON is not a valid Lottie animation document.")
        return {**info, "type": "lottie", "width": data["w"], "height": data["h"],
                "fps": data["fr"], "duration": (data["op"] - data.get("ip", 0)) / data["fr"]}
    image_magic = prefix.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")) or (prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP")
    if image_magic:
        try:
            from PIL import Image
        except ImportError:
            raise AssetError("Install Pillow to validate image decoding: python -m pip install Pillow") from None
        try:
            with Image.open(file) as image:
                image.verify()
            with Image.open(file) as image:
                frames = getattr(image, "n_frames", 1)
                alpha_min, alpha_max = 255, 0
                duration = 0
                for frame in range(frames):
                    image.seek(frame)
                    lo, hi = image.convert("RGBA").getchannel("A").getextrema()
                    alpha_min, alpha_max = min(alpha_min, lo), max(alpha_max, hi)
                    duration += image.info.get("duration", 0)
                return {**info, "type": "image", "format": image.format,
                        "width": image.width, "height": image.height, "frames": frames,
                        "duration": duration / 1000 if frames > 1 else None,
                        "alphaMin": alpha_min, "alphaMax": alpha_max,
                        "hasTransparentPixels": alpha_min < 255}
        except (OSError, ValueError, EOFError) as error:
            raise AssetError(f"Image decoder rejected the file: {type(error).__name__}") from None
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise AssetError("Unknown image signature; install ffprobe to verify audio/video.")
    probe = subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(file)],
                           capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
    if probe.returncode:
        raise AssetError("ffprobe rejected the file; it is not valid media.")
    try:
        data = json.loads(probe.stdout)
        streams = data.get("streams", [])
        videos = [s for s in streams if s.get("codec_type") == "video"]
        audios = [s for s in streams if s.get("codec_type") == "audio"]
        if not videos and not audios:
            raise AssetError("No audio or video stream found.")
        duration = float(data.get("format", {}).get("duration", 0))
        if duration <= 0:
            raise AssetError("Media has no positive duration.")
        result = {**info, "type": "video" if videos else "audio", "duration": duration,
                  "audioStreams": len(audios)}
        if videos:
            result.update(width=videos[0]["width"], height=videos[0]["height"], fps=videos[0].get("avg_frame_rate"))
        return result
    except (ValueError, KeyError, TypeError):
        raise AssetError("Malformed ffprobe media metadata.") from None


def _check_source(url):
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or parts.username or parts.password or not any(host == suffix or host.endswith("." + suffix) for suffix in ALLOWED_SUFFIXES):
        raise AssetError("Downloads require an HTTPS Pixabay/Mixkit/official Noto URL.")


def update_manifest(manifest, entry):
    manifest = Path(manifest)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    lock = manifest.with_name(manifest.name + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise AssetError("Manifest is in use. Retry after the other download finishes; inspect stale .lock after a crash.") from None
    try:
        os.close(fd)
        existing = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
        if not isinstance(existing, list):
            raise AssetError("Sources manifest must contain an array.")
        existing = [e for e in existing if e.get("file") != entry["file"]]
        existing.append(entry)
        atomic_json(manifest, existing)
    finally:
        lock.unlink(missing_ok=True)


def download(url, out, source_page=None, provider=None, query=None, author=None,
             manifest=None, overwrite=False, attempts=3, max_bytes=300 * 1024 * 1024):
    _check_source(url)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest = Path(manifest or out.parent / "sources.json")
    clean_url = safe_url(url)
    reused = False
    if out.exists() and not overwrite:
        info = inspect_media(out)
        entries = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
        matching = next((e for e in entries if e.get("file") == out.name and e.get("sourceURL") == clean_url and e.get("sha256") == info["sha256"]), None)
        if not matching:
            raise AssetError("Output already exists without matching source/hash receipt. Choose a new name or --overwrite.")
        reused = True
    else:
        partial = out.with_name(out.name + ".partial")
        try:
            for attempt in range(attempts):
                try:
                    req = urllib.request.Request(url, headers={**HEADERS, "Referer": source_page or "https://pixabay.com/"})
                    with _open(req, timeout=60) as response, partial.open("wb") as target:
                        if getattr(response, "status", 200) != 200:
                            raise AssetError(f"Unexpected HTTP status {response.status}")
                        total = 0
                        while True:
                            chunk = response.read(1024 * 1024)
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > max_bytes:
                                raise AssetError("Download exceeds --max-mb limit.")
                            target.write(chunk)
                    info = inspect_media(partial)
                    partial.replace(out)
                    break
                except urllib.error.HTTPError as error:
                    error.close()
                    if error.code not in RETRY_CODES or attempt == attempts - 1:
                        raise AssetError(f"HTTP {error.code}: {clean_url}") from None
                except (urllib.error.URLError, TimeoutError, OSError) as error:
                    if attempt == attempts - 1:
                        raise AssetError(f"Network failure for {clean_url}: {type(error).__name__}") from None
                time.sleep(min(2 ** attempt, 4))
        finally:
            partial.unlink(missing_ok=True)
    entry = {"file": out.name, "provider": provider or urllib.parse.urlsplit(url).hostname,
             "sourceURL": clean_url, "pageURL": safe_url(source_page) if source_page else None,
             "query": query, "author": author,
             "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat(), **info}
    update_manifest(manifest, entry)
    return {"status": "reused" if reused else "downloaded", "file": str(out), **info}


def normalize_codepoint(value, emoji=False):
    if emoji:
        parts = [f"{ord(char):x}" for char in value.strip()]
    else:
        value = value.lower().strip().replace("emoji_u", "").replace("u+", "").replace("-", "_").replace(" ", "_")
        parts = value.split("_")
        if any(not re.fullmatch(r"[0-9a-f]{2,6}", part) for part in parts):
            raise AssetError("Invalid codepoint; use e.g. 1f911 or 2764_fe0f.")
        parts = [f"{int(part, 16):x}" for part in parts]
    if not parts:
        raise AssetError("Empty emoji.")
    for part in parts:
        if not 0 <= int(part, 16) <= 0x10FFFF:
            raise AssetError("Unicode codepoint is out of range.")
    return "_".join(parts)


def noto(emoji, codepoint, fmt, out, fallback=None, cache_dir=None, refresh=False):
    cache = Path(cache_dir or Path(out).parent / ".cache" / "noto") / "api.json"
    data, _ = cached_json(INDEX_URL, cache, 24 * 3600, refresh=refresh)
    if not isinstance(data, dict) or not isinstance(data.get("icons"), list):
        raise AssetError("Official Noto index schema changed; expected icons[].codepoint.")
    available = {str(x.get("codepoint", "")).lower() for x in data["icons"] if isinstance(x, dict)}
    original = normalize_codepoint(emoji if emoji is not None else codepoint, emoji=emoji is not None)
    candidates = [original] + [normalize_codepoint(x) for x in (fallback or [])]
    failures = []
    for candidate in candidates:
        variants = [candidate, "_".join(x for x in candidate.split("_") if x != "fe0f")]
        selected = next((x for x in variants if x in available), None)
        if selected is None:
            failures.append(f"{candidate}: absent from official animated index")
            continue
        url = f"https://fonts.gstatic.com/s/e/notoemoji/latest/{selected}/" + ("512.gif" if fmt == "gif" else "lottie.json")
        try:
            result = download(url, out, source_page="https://googlefonts.github.io/noto-emoji-animation/",
                              provider="Google Noto Animated Emoji", query=selected)
            return {**result, "requestedCodepoint": original, "selectedCodepoint": selected,
                    "fallbackUsed": selected not in [original, "_".join(x for x in original.split("_") if x != "fe0f")]}
        except AssetError as error:
            failures.append(f"{selected}: {error}")
    raise AssetError("No requested animated Emoji could be downloaded. " + "; ".join(failures) + ". Supply an explicitly chosen --fallback codepoint or choose another material; existing files were preserved.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("pixabay-search")
    search.add_argument("--query", required=True)
    search.add_argument("--kind", choices=["photo", "video"], required=True)
    search.add_argument("--out", required=True, type=Path)
    search.add_argument("--per-page", type=int, choices=range(3, 201), default=12)
    search.add_argument("--cache-dir", type=Path)
    search.add_argument("--refresh", action="store_true")
    dl = sub.add_parser("download")
    dl.add_argument("--url", required=True)
    dl.add_argument("--out", type=Path, required=True)
    dl.add_argument("--source-page")
    dl.add_argument("--provider")
    dl.add_argument("--query")
    dl.add_argument("--author")
    dl.add_argument("--manifest", type=Path)
    dl.add_argument("--overwrite", action="store_true")
    dl.add_argument("--max-mb", type=int, default=300)
    nt = sub.add_parser("noto")
    group = nt.add_mutually_exclusive_group(required=True)
    group.add_argument("--emoji")
    group.add_argument("--codepoint")
    nt.add_argument("--format", dest="fmt", choices=["gif", "lottie"], default="gif")
    nt.add_argument("--out", required=True, type=Path)
    nt.add_argument("--fallback", action="append", help="Explicit alternate codepoint, repeatable in preference order")
    nt.add_argument("--cache-dir", type=Path)
    nt.add_argument("--refresh", action="store_true")
    check = sub.add_parser("inspect")
    check.add_argument("--file", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "pixabay-search":
        result = pixabay_search(args.query, args.kind, args.out, args.per_page, args.refresh, args.cache_dir)
    elif args.command == "download":
        result = download(args.url, args.out, args.source_page, args.provider, args.query, args.author,
                          args.manifest, args.overwrite, max_bytes=args.max_mb * 1024 * 1024)
    elif args.command == "noto":
        result = noto(args.emoji, args.codepoint, args.fmt, args.out, args.fallback, args.cache_dir, args.refresh)
    else:
        result = {"file": str(args.file), **inspect_media(args.file)}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (AssetError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"status": "error", "message": str(error)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
