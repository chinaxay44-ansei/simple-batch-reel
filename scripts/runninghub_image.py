#!/usr/bin/env python3
"""Resumable RunningHub image client. One work directory represents one paid job.

Network transport uses Python's verified HTTPS stack; Pillow validates images.
Never retries a generation POST. Queries and downloads have bounded retries.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://www.runninghub.ai/openapi/v2"
ENDPOINTS = {"text": "rhart-image-g-2/text-to-image", "edit": "rhart-image-g-2/image-to-image"}
USER_AGENT = "BreakBoundariesReel/1.0"
MAX_IMAGE_BYTES = 64 * 1024 * 1024


class VerifiedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        if request.get_method() == "POST" or urllib.parse.urlsplit(new_url).scheme != "https":
            raise urllib.error.HTTPError(request.full_url, code, "API POST redirects and HTTPS downgrades are not followed", headers, fp)
        return super().redirect_request(request, fp, code, message, headers, new_url)


class JobError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None):
        self.code, self.message = code, message
        self.details = details or {}
        super().__init__(message)


def emit(event: str, **details: Any) -> None:
    print(json.dumps({"event": event, **details}, ensure_ascii=False), flush=True)


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise JobError("INVALID_STATE", f"Cannot read {path.name}: {type(error).__name__}") from error


@contextmanager
def directory_lock(directory: Path):
    """Do not guess whether an existing lock is stale, especially on shared disks."""
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / ".runninghub.lock"
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as error:
        raise JobError("JOB_LOCKED", "Another process owns this job. If it crashed, confirm it has stopped before removing .runninghub.lock.") from error
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid(), "createdAt": time.time()}, stream)
        yield
    finally:
        lock.unlink(missing_ok=True)


def accelerate_url(url: str) -> str | None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.username or parts.password:
        return None
    host = parts.hostname or ""
    match = re.fullmatch(r"([a-zA-Z0-9-]+)\.cos\.[a-zA-Z0-9-]+\.myqcloud\.com", host)
    if not match or ".cos.accelerate." in host:
        return None
    return urllib.parse.urlunsplit((parts.scheme, match[1] + ".cos.accelerate.myqcloud.com", parts.path, parts.query, parts.fragment))


def validate_image(path: Path, require_alpha: bool = False) -> dict:
    try:
        from PIL import Image
    except ImportError as error:
        raise JobError("DEPENDENCY_MISSING", "Install Pillow: python -m pip install Pillow") from error
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise JobError("INVALID_IMAGE", "Expected PNG, JPEG or WebP image data.")
            if min(image.size) <= 0 or image.width * image.height > 100_000_000:
                raise JobError("INVALID_IMAGE", "Image dimensions are invalid or exceed the supported limit.")
            image.load()
            alpha = None
            if "A" in image.getbands() or "transparency" in image.info:
                alpha = image.convert("RGBA").getchannel("A").getextrema()
            info = {"format": image.format, "width": image.width, "height": image.height,
                    "alphaRange": list(alpha) if alpha else None,
                    "hasTransparentPixels": bool(alpha and alpha[0] < 255),
                    "hasVisiblePixels": alpha is None or alpha[1] > 0}
            info["bytes"] = path.stat().st_size
            info["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            if require_alpha and not (info["hasTransparentPixels"] and info["hasVisiblePixels"]):
                raise JobError("ALPHA_REQUIRED", "The returned image is fully opaque or completely transparent. A usable transparent image requires both visible and transparent pixels. No matting or new generation was performed.", info)
    except JobError:
        raise
    except Exception as error:
        raise JobError("INVALID_IMAGE", f"Image decoding/integrity check failed: {type(error).__name__}") from error
    return info


def image_input(value: str) -> tuple[str, dict]:
    if value.startswith("https://"):
        return value, {"url": value}
    source = Path(value).expanduser().resolve()
    if not source.is_file():
        raise JobError("INPUT_MISSING", f"Image not found: {source}")
    size = source.stat().st_size
    if size > 30 * 1024 * 1024:
        raise JobError("INPUT_TOO_LARGE", "An edit source exceeds 30 MiB; provide a supported public HTTPS URL instead.")
    content = source.read_bytes()
    mime = mimetypes.guess_type(source.name)[0]
    if mime not in {"image/png", "image/jpeg", "image/webp"}:
        raise JobError("INPUT_FORMAT", "Edit sources must be PNG, JPEG or WebP.")
    return "data:" + mime + ";base64," + base64.b64encode(content).decode("ascii"), {"file": source.name, "sha256": hashlib.sha256(content).hexdigest(), "bytes": size}


def make_request(args) -> tuple[str, dict, dict]:
    if bool(args.prompt) == bool(args.prompt_file):
        raise JobError("PROMPT_REQUIRED", "Supply exactly one of --prompt or --prompt-file.")
    prompt = Path(args.prompt_file).read_text(encoding="utf-8-sig") if args.prompt_file else args.prompt
    if not 1 <= len(prompt.strip()) <= 20000:
        raise JobError("INVALID_PROMPT", "Prompt must contain 1–20000 characters.")
    payload = {"prompt": prompt, "aspectRatio": args.aspect_ratio, "resolution": args.resolution}
    record = dict(payload)
    if args.background:
        payload["background"] = args.background
        record["background"] = args.background
    if args.mode == "edit":
        if not 1 <= len(args.image) <= 10:
            raise JobError("IMAGES_REQUIRED", "Edit mode requires 1–10 --image values.")
        image_pairs = [image_input(value) for value in args.image]
        payload["imageUrls"] = [pair[0] for pair in image_pairs]
        record["images"] = [pair[1] for pair in image_pairs]
    elif args.image:
        raise JobError("UNEXPECTED_IMAGE", "--image requires --mode edit.")
    record.update({"endpoint": ENDPOINTS[args.mode], "requireAlpha": args.require_alpha})
    return ENDPOINTS[args.mode], payload, record


class Client:
    def __init__(self, workdir: Path, api_key: str | None = None, proxy: str | None = None,
                 timeout: float = 30, max_download_bytes: int = MAX_IMAGE_BYTES):
        self.workdir = Path(workdir).expanduser().resolve()
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.workdir / "state.json"
        self.api_key = api_key or os.environ.get("RUNNINGHUB_API_KEY", "").strip()
        self.timeout, self.max_download_bytes = timeout, max_download_bytes
        # None respects system/environment proxy settings; there is no localhost/IP assumption.
        self.opener = urllib.request.build_opener(VerifiedRedirect(), urllib.request.ProxyHandler({"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener(VerifiedRedirect())

    def require_key(self):
        if not self.api_key:
            raise JobError("API_KEY_REQUIRED", "Set RUNNINGHUB_API_KEY in the environment. Never include the key in a shared skill/archive.")

    def state(self) -> dict:
        if not self.state_path.exists():
            raise JobError("STATE_MISSING", "No saved job. Submit a new job once, or adopt a known task with resume --task-id.")
        state = read_json(self.state_path)
        if not isinstance(state, dict) or state.get("schemaVersion") != 1:
            raise JobError("INVALID_STATE", "Unsupported state schema.")
        return state

    def save(self, state: dict):
        state["updatedAt"] = time.time()
        atomic_json(self.state_path, state)

    def post(self, endpoint: str, payload: dict) -> dict:
        self.require_key()
        request = urllib.request.Request(BASE_URL + "/" + endpoint, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.api_key, "User-Agent": USER_AGENT}, method="POST")
        with self.opener.open(request, timeout=self.timeout) as response:
            content = response.read(4 * 1024 * 1024 + 1)
        if len(content) > 4 * 1024 * 1024:
            raise JobError("INVALID_RESPONSE", "API response exceeds 4 MiB.")
        value = json.loads(content)
        if not isinstance(value, dict):
            raise JobError("INVALID_RESPONSE", "API response must be a JSON object.")
        return value

    def submit(self, endpoint: str, payload: dict, record: dict) -> dict:
        self.require_key()
        digest = hashlib.sha256(json.dumps({"endpoint": endpoint, "payload": payload}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        with directory_lock(self.workdir):
            if self.state_path.exists():
                previous = self.state()
                if previous.get("inputHash") != digest:
                    raise JobError("INPUT_CHANGED", "This directory belongs to another request. Use a new job directory for intentionally new generation.")
                if previous.get("taskId"):
                    emit("existing_task", taskId=previous["taskId"], status=previous["status"])
                    return previous
                raise JobError("SUBMISSION_AMBIGUOUS", "Submission was already attempted. No automatic paid retry. Find the task in RunningHub and use resume --task-id, or intentionally start a separate job after checking the account.")
            state = {"schemaVersion": 1, "status": "submitting", "inputHash": digest, "request": record, "createdAt": time.time()}
            self.save(state)  # Durable before the only generation POST.
            atomic_json(self.workdir / "request.json", record)
            try:
                response = self.post(endpoint, payload)
            except urllib.error.HTTPError as error:
                # 5xx can follow acceptance; even explicit HTTP rejection is not automatically retried.
                state.update(status="ambiguous" if error.code >= 500 or error.code in {408, 429} else "rejected",
                             lastError={"code": "HTTP_ERROR", "httpStatus": error.code})
                self.save(state)
                raise JobError("SUBMISSION_AMBIGUOUS" if state["status"] == "ambiguous" else "SUBMISSION_REJECTED", f"Generation POST returned HTTP {error.code}; no retry. Check the provider before starting a new paid job.") from error
            except Exception as error:
                state.update(status="ambiguous", lastError={"code": "SUBMISSION_AMBIGUOUS", "exception": type(error).__name__})
                self.save(state)
                raise JobError("SUBMISSION_AMBIGUOUS", "Submission response was not received or could not be parsed. A task may exist; do not resubmit automatically. Recover taskId from the provider.") from error
            atomic_json(self.workdir / "submit-response.json", response)
            task_id = response.get("taskId")
            if not task_id:
                state.update(status="ambiguous", lastError={"code": "TASK_ID_MISSING"})
                self.save(state)
                raise JobError("SUBMISSION_AMBIGUOUS", "Response has no taskId. Inspect submit-response.json and the provider dashboard; no second generation POST was made.")
            state.update(taskId=str(task_id), status=response.get("status", "QUEUED"))
            if response.get("status") == "SUCCESS":
                atomic_json(self.workdir / "final-response.json", response)
            self.save(state)
            emit("submitted", taskId=state["taskId"], status=state["status"])
            return state

    def adopt(self, task_id: str):
        with directory_lock(self.workdir):
            state = self.state() if self.state_path.exists() else {"schemaVersion": 1, "createdAt": time.time(), "request": {}}
            if state.get("taskId") and state["taskId"] != task_id:
                raise JobError("TASK_MISMATCH", "This workdir is already associated with a different taskId.")
            state.update(taskId=task_id, status="QUEUED")
            self.save(state)
        emit("adopted", taskId=task_id)

    def resume(self, max_wait: float = 180, interval: float = 5, refresh: bool = False) -> dict:
        with directory_lock(self.workdir):
            return self._resume(max_wait, interval, refresh)

    def _resume(self, max_wait: float = 180, interval: float = 5, refresh: bool = False) -> dict:
        state = self.state()
        if not refresh and (self.workdir / "final-response.json").exists():
            final = read_json(self.workdir / "final-response.json")
            if final.get("status") == "SUCCESS":
                return final
        if not state.get("taskId"):
            raise JobError("TASK_ID_REQUIRED", "No taskId was received. Recover it from the provider and use resume --task-id; do not automatically submit again.")
        self.require_key()
        deadline = time.monotonic() + max_wait
        failures = 0
        while True:
            try:
                response = self.post("query", {"taskId": state["taskId"]})
                failures = 0
            except Exception as error:
                if isinstance(error, urllib.error.HTTPError) and error.code in {400, 401, 403, 404}:
                    state["lastError"] = {"code": "QUERY_REJECTED", "httpStatus": error.code}
                    self.save(state)
                    raise JobError("QUERY_REJECTED", f"Query returned HTTP {error.code}; inspect credentials/taskId. Task is retained.") from error
                failures += 1
                state["lastError"] = {"code": "QUERY_NETWORK", "exception": type(error).__name__}
                self.save(state)
                if failures >= 3 or time.monotonic() >= deadline:
                    raise JobError("QUERY_INTERRUPTED", "Query retries exhausted. Rerun resume with the same workdir; no generation will be repeated.") from error
                time.sleep(min(interval, max(0, deadline - time.monotonic())))
                continue
            atomic_json(self.workdir / "last-query.json", response)
            status = response.get("status", "UNKNOWN")
            state.update(status=status)
            if response.get("usage") is not None:
                state["usage"] = response["usage"]
            self.save(state)
            emit("task_status", taskId=state["taskId"], status=status)
            if status == "SUCCESS":
                if not response.get("results"):
                    raise JobError("RESULT_MISSING", "SUCCESS response has no results. The response is saved; resume later, without submitting again.")
                atomic_json(self.workdir / "final-response.json", response)
                emit("usage", usage=response.get("usage"))
                return response
            if status == "FAILED":
                atomic_json(self.workdir / "final-response.json", response)
                raise JobError("TASK_FAILED", f"Generation failed: {response.get('errorCode', '')} {response.get('errorMessage', '')}")
            if status not in {"RUNNING", "QUEUED", "PENDING"}:
                raise JobError("UNKNOWN_STATUS", "Unexpected query status. Inspect last-query.json; no new generation was submitted.")
            if time.monotonic() >= deadline:
                raise JobError("WAIT_LIMIT", "Task is still running. Use resume with the same workdir to continue.")
            time.sleep(min(interval, max(0, deadline - time.monotonic())))

    def fetch_to(self, url: str, partial: Path):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/png,image/jpeg,image/webp"})
        with self.opener.open(request, timeout=self.timeout) as response, partial.open("wb") as output:
            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" in content_type or "application/json" in content_type:
                raise JobError("INVALID_DOWNLOAD", "Asset server returned HTML/JSON instead of an image.")
            written = 0
            while True:
                block = response.read(128 * 1024)
                if not block:
                    break
                written += len(block)
                if written > self.max_download_bytes:
                    raise JobError("DOWNLOAD_TOO_LARGE", "Image exceeds the configured download size limit.")
                output.write(block)
            output.flush()
            os.fsync(output.fileno())

    def download(self, require_alpha: bool = False, result_index: int = 0) -> dict:
        with directory_lock(self.workdir):
            return self._download(require_alpha, result_index)

    def metadata_file(self, value: Any, result_index: int, rejected: bool = False) -> Path:
        prefix = "rejected-image-" if rejected else "image-"
        if not isinstance(value, str) or not re.fullmatch(re.escape(prefix + str(result_index)) + r"\.(png|jpg|webp)", value):
            raise JobError("INVALID_METADATA", "Saved image metadata contains an invalid output filename.")
        candidate = self.workdir / value
        if candidate.resolve().parent != self.workdir:
            raise JobError("INVALID_METADATA", "Saved image metadata points outside its job directory.")
        return candidate

    def _download(self, require_alpha: bool = False, result_index: int = 0) -> dict:
        state = self.state()
        final = read_json(self.workdir / "final-response.json")
        if final.get("status") != "SUCCESS":
            raise JobError("RESULT_NOT_READY", "Saved task is not successful. Use resume to query the existing task.")
        results = final.get("results") or []
        if not 0 <= result_index < len(results):
            raise JobError("RESULT_INDEX", "Result index does not exist.")
        required = require_alpha or bool(state.get("request", {}).get("requireAlpha"))
        metadata_path = self.workdir / f"image-{result_index}.json"
        if metadata_path.exists():
            previous = read_json(metadata_path)
            destination = self.metadata_file(previous.get("file"), result_index)
            if destination.exists():
                info = validate_image(destination, required)
                if info["sha256"] != previous.get("sha256"):
                    raise JobError("OUTPUT_CHANGED", "An existing output was edited. Preserve it and choose another workdir/output rather than overwriting it.")
                emit("download_cached", file=str(destination), **info)
                return previous
        result = results[result_index]
        url = result.get("url") or result.get("outputUrl")
        parts = urllib.parse.urlsplit(url) if isinstance(url, str) else None
        if not parts or parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.password is not None:
            raise JobError("INVALID_RESULT_URL", "A successful result must contain an HTTPS image URL without embedded credentials.")
        url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
        rejection_path = self.workdir / f"rejected-image-{result_index}.json"
        if required and rejection_path.exists():
            rejected = read_json(rejection_path)
            review_file = self.metadata_file(rejected.get("file"), result_index, rejected=True)
            if rejected.get("resultURLHash") == url_hash and review_file.exists():
                info = validate_image(review_file)
                if info["sha256"] != rejected.get("sha256"):
                    raise JobError("OUTPUT_CHANGED", "The retained rejected image was edited. Inspect it before retrying.")
                raise JobError("ALPHA_REQUIRED", "This result already failed alpha validation. Review the retained rejected image; the same URL was not downloaded again.", rejected)
        candidates = [url]
        accelerated = accelerate_url(url)
        if accelerated:
            candidates.append(accelerated)
        partial = self.workdir / f"image-{result_index}.partial"
        errors = []
        for candidate_index, candidate in enumerate(candidates):
            for attempt in range(2):
                try:
                    self.fetch_to(candidate, partial)
                    info = validate_image(partial, required)
                    suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}[info["format"]]
                    destination = self.workdir / f"image-{result_index}{suffix}"
                    if destination.exists():
                        raise JobError("OUTPUT_EXISTS", "Untracked image output exists; inspect it instead of overwriting it.")
                    os.replace(partial, destination)
                    metadata = {"file": destination.name, "taskId": state.get("taskId"), "route": "original" if candidate_index == 0 else "cos.accelerate", **info, "usage": final.get("usage")}
                    atomic_json(metadata_path, metadata)
                    state.update(status="downloaded", lastError=None)
                    self.save(state)
                    emit("downloaded", outputFile=str(destination), **metadata)
                    return metadata
                except JobError as error:
                    if error.code == "ALPHA_REQUIRED":
                        suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}[error.details["format"]]
                        rejected_file = self.workdir / f"rejected-image-{result_index}{suffix}"
                        if rejected_file.exists():
                            # Never silently overwrite an older rejected result after a URL refresh.
                            partial.unlink(missing_ok=True)
                            raise JobError("OUTPUT_EXISTS", "A rejected review image already exists. Inspect it before retrying this result.") from error
                        os.replace(partial, rejected_file)
                        rejection = {"file": rejected_file.name, "taskId": state.get("taskId"),
                                     "error": "ALPHA_REQUIRED", "resultURLHash": url_hash,
                                     "route": "original" if candidate_index == 0 else "cos.accelerate",
                                     **error.details}
                        atomic_json(rejection_path, rejection)
                        state["lastError"] = {"code": error.code, "message": error.message, "review": rejection}
                        self.save(state)
                        emit("image_rejected", outputFile=str(rejected_file), **rejection)
                        raise
                    # A valid opaque image cannot become transparent by retrying a URL.
                    if error.code in {"OUTPUT_EXISTS", "DEPENDENCY_MISSING", "DOWNLOAD_TOO_LARGE"}:
                        state["lastError"] = {"code": error.code, "message": error.message}
                        self.save(state)
                        raise
                    errors.append({"route": candidate_index, "attempt": attempt + 1, "error": error.code})
                except Exception as error:
                    errors.append({"route": candidate_index, "attempt": attempt + 1, "error": type(error).__name__})
                if attempt == 0:
                    time.sleep(1)
        state["lastError"] = {"code": "DOWNLOAD_INTERRUPTED", "attempts": errors}
        self.save(state)
        raise JobError("DOWNLOAD_INTERRUPTED", "Both original and available acceleration download routes failed. Task/results are retained. Retry download later; do not generate again.")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("command", choices=["submit", "resume", "download"])
    result.add_argument("--workdir", required=True, type=Path, help="Persistent directory for exactly one generation job")
    result.add_argument("--proxy", help="Optional HTTP(S) proxy; default respects environment/system settings")
    result.add_argument("--timeout", type=float, default=30)
    result.add_argument("--max-wait", type=float, default=180)
    result.add_argument("--poll-interval", type=float, default=5)
    result.add_argument("--mode", choices=ENDPOINTS, default="text")
    result.add_argument("--prompt")
    result.add_argument("--prompt-file", type=Path)
    result.add_argument("--image", action="append", default=[])
    result.add_argument("--aspect-ratio", default="1:1", choices=["1:1", "3:2", "2:3", "5:4", "4:5", "16:9", "9:16", "21:9", "3:4", "4:3", "9:21", "1:2", "2:1", "1:3", "3:1"])
    result.add_argument("--resolution", choices=["1k", "2k", "4k"], default="1k")
    result.add_argument("--background", choices=["transparent", "opaque", "auto"], help="Experimental pass-through parameter; alpha support must be validated from the returned file")
    result.add_argument("--require-alpha", action="store_true")
    result.add_argument("--task-id", help="Adopt an existing provider task; does not generate a new one")
    result.add_argument("--result-index", type=int, default=0)
    result.add_argument("--submit-only", action="store_true")
    result.add_argument("--refresh", action="store_true", help="Query the same task again even when a final response is cached")
    return result


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    if args.timeout <= 0 or args.max_wait < 0 or args.poll_interval <= 0:
        emit("error", code="INVALID_LIMIT", message="Timeout and poll interval must be positive; max-wait must be non-negative.")
        return 2
    client = Client(args.workdir, proxy=args.proxy, timeout=args.timeout)
    try:
        if args.command == "submit":
            if args.task_id:
                raise JobError("ARGUMENT_CONFLICT", "--task-id is only used with resume.")
            endpoint, payload, record = make_request(args)
            client.submit(endpoint, payload, record)
            if args.submit_only:
                return 0
            client.resume(args.max_wait, args.poll_interval, args.refresh)
        elif args.command == "resume":
            if args.task_id:
                client.adopt(args.task_id)
            client.resume(args.max_wait, args.poll_interval, args.refresh)
        client.download(args.require_alpha, args.result_index)
        return 0
    except KeyboardInterrupt:
        emit("error", code="INTERRUPTED", message="Job state is saved. Continue with resume/download; do not automatically submit again.")
        return 130
    except JobError as error:
        emit("error", code=error.code, message=error.message, details=error.details, workdir=str(client.workdir))
        return 2
    except Exception as error:
        emit("error", code="UNEXPECTED_ERROR", message=type(error).__name__, workdir=str(client.workdir))
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
