#!/usr/bin/env python3
"""Run independent prepare/render jobs, or ASR-only jobs awaiting AI review."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from prepare import PrepareError, default_project_path, prepare, read_json, write_json


def relative_path(value, base, label):
    if not isinstance(value, str) or not value.strip():
        raise PrepareError(f'{label} must be a local path string.')
    p = Path(value).expanduser()
    return (base / p).resolve() if not p.is_absolute() else p.resolve()


def npm_command():
    node = shutil.which('node')
    npm = shutil.which('npm.cmd') if os.name == 'nt' else shutil.which('npm')
    npm = npm or shutil.which('npm')
    if not node or not npm:
        raise PrepareError('Node.js and npm are required for --install.')
    # Running npm's JS entrypoint avoids shell quoting and cmd.exe interpolation.
    npm_path = Path(npm).resolve()
    candidates = [npm_path.parent / 'node_modules/npm/bin/npm-cli.js', npm_path.parent.parent / 'lib/node_modules/npm/bin/npm-cli.js', npm_path]
    for path in candidates:
        if path.is_file() and path.suffix == '.js':
            return [node, str(path)]
    if os.name != 'nt':
        return [npm]
    raise PrepareError('Could not locate npm-cli.js beside npm.cmd. Install a standard Node.js/npm distribution or run npm ci manually in the prepared project.')


def run_logged(command, cwd, log, env, timeout):
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('w', encoding='utf-8') as stream:
        try:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise PrepareError(f'Step timed out after {timeout}s. See {log}') from None
        except OSError as exc:
            raise PrepareError(f'Could not start {command[0]}: {exc}') from None
    if result.returncode:
        raise PrepareError(f'Step exited {result.returncode}. See {log}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--report', type=Path, help='New report path; default beside manifest with a timestamp')
    parser.add_argument('--render', action='store_true')
    dependencies = parser.add_mutually_exclusive_group()
    dependencies.add_argument('--install', action='store_true')
    dependencies.add_argument('--shared-root', type=Path, help='Link only an exactly compatible shared dependency profile')
    parser.add_argument('--npm-cache', type=Path)
    parser.add_argument('--asr-only', action='store_true', help='Jobs use id/video/asrOut[/language]; output remains raw and must be AI-reviewed')
    parser.add_argument('--timeout', type=int, default=3600, help='Maximum seconds per npm/render/ASR command')
    args = parser.parse_args(argv)
    if args.asr_only and (args.render or args.install or args.shared_root):
        raise PrepareError('--asr-only cannot be combined with --render, --install or --shared-root.')
    if args.timeout <= 0:
        raise PrepareError('--timeout must be positive.')
    manifest = args.manifest.expanduser().resolve()
    data = read_json(manifest)
    jobs = data.get('jobs') if isinstance(data, dict) else None
    if not isinstance(jobs, list) or not jobs:
        raise PrepareError('Manifest must contain a nonempty jobs array.')
    timestamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    report = args.report.expanduser().resolve() if args.report else manifest.parent / f'batch-report-{timestamp}.json'
    if report.exists():
        raise PrepareError(f'Report already exists: {report}; choose a new report path.')
    seen_ids, seen_outs = set(), set()
    for i, job in enumerate(jobs):
        if not isinstance(job, dict):
            raise PrepareError(f'Job {i} must be an object.')
        job_id = job.get('id')
        if not isinstance(job_id, str) or not job_id.strip() or job_id in seen_ids:
            raise PrepareError(f'Job {i} needs a unique nonempty id.')
        seen_ids.add(job_id)
        key = 'asrOut' if args.asr_only else 'out'
        if not args.asr_only and 'out' not in job:
            video = relative_path(job.get('video'), manifest.parent, f'Job {job_id}.video')
            out = default_project_path(video)
        else:
            out = relative_path(job.get(key), manifest.parent, f'Job {job_id}.{key}')
        identity = os.path.normcase(str(out))
        if identity in seen_outs:
            raise PrepareError(f'Two jobs target the same output: {out}')
        seen_outs.add(identity)
        if out == report or report.is_relative_to(out):
            raise PrepareError('Report must be outside job output directories.')
    report.parent.mkdir(parents=True, exist_ok=True)
    results = []
    for job in jobs:
        started = time.monotonic()
        record = {'id': job['id'], 'status': 'failed', 'phase': 'asr' if args.asr_only else 'prepare'}
        try:
            video = relative_path(job.get('video'), manifest.parent, job['id'] + '.video')
            if args.asr_only:
                out = relative_path(job['asrOut'], manifest.parent, job['id'] + '.asrOut')
                record['out'] = str(out)
                if out.exists():
                    raise PrepareError(f'ASR output already exists: {out}; choose a new directory.')
                asr = Path(__file__).with_name('transcribe_video.py')
                if not asr.is_file():
                    raise PrepareError('The portable skill is missing scripts/transcribe_video.py.')
                command = [sys.executable, str(asr), '--video', str(video), '--out', str(out)]
                if 'language' in job:
                    if not isinstance(job['language'], str) or not job['language'].strip():
                        raise PrepareError('Job language must be a nonempty language code.')
                    command.extend(['--language', job['language']])
                result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=args.timeout)
                if result.returncode:
                    detail = (result.stderr or result.stdout)[-1200:]
                    raise PrepareError(f'ASR exited {result.returncode}: {detail}')
                asr_result = read_json(out / 'result.json')
                if asr_result.get('status') != 'raw_requires_ai_review':
                    raise PrepareError('ASR returned an unexpected status; inspect the job output.')
                record.update(status='raw_requires_ai_review', provider=asr_result.get('provider'), durationSeconds=asr_result.get('durationSeconds'))
            else:
                captions = relative_path(job.get('captions'), manifest.parent, job['id'] + '.captions')
                plan = relative_path(job.get('plan'), manifest.parent, job['id'] + '.plan')
                out = (relative_path(job['out'], manifest.parent, job['id'] + '.out')
                       if 'out' in job else default_project_path(video))
                record['out'] = str(out)
                prepared = prepare(video, captions, plan, out)
                record.update(status='prepared', durationSeconds=prepared['durationSeconds'], captionCount=prepared['captionCount'], warnings=prepared['warnings'])
                env = os.environ.copy()
                local_temp = out / '.cache/tmp'
                local_temp.mkdir(parents=True, exist_ok=True)
                env['TEMP'] = env['TMP'] = str(local_temp)
                if args.npm_cache:
                    env['npm_config_cache'] = str(args.npm_cache.expanduser().resolve())
                env['npm_config_update_notifier'] = 'false'
                if args.install:
                    record['phase'] = 'install'
                    command = npm_command() + (['ci'] if (out / 'package-lock.json').is_file() else ['install']) + ['--no-audit', '--no-fund']
                    run_logged(command, out, out / 'logs/install.log', env, args.timeout)
                elif args.shared_root:
                    record['phase'] = 'link_shared'
                    helper = Path(__file__).with_name('link_shared_deps.py')
                    run_logged([sys.executable, str(helper), '--project', str(out), '--shared-root', str(args.shared_root.expanduser().resolve())], out, out / 'logs/link_shared.log', env, args.timeout)
                if args.render:
                    record['phase'] = 'render'
                    node = shutil.which('node')
                    if not node:
                        raise PrepareError('Node.js is required for --render.')
                    if not (out / 'node_modules/@remotion/renderer/package.json').is_file():
                        raise PrepareError('Remotion dependencies are missing; use --shared-root or --install with --render.')
                    run_logged([node, str(out / 'render.mjs'), 'video'], out, out / 'logs/render.log', env, args.timeout)
                    record['status'] = 'rendered'
                record['phase'] = 'complete'
        except (PrepareError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            record['status'] = 'failed'
            record['error'] = str(exc)
        record['elapsedSeconds'] = round(time.monotonic() - started, 3)
        results.append(record)
        snapshot = {'mode': 'asr-only' if args.asr_only else 'prepare-render', 'manifest': str(manifest), 'results': results, 'complete': len(results) == len(jobs)}
        # Persist after every job so an interrupted batch retains completed results.
        temp_report = report.with_name(report.name + '.partial')
        write_json(temp_report, snapshot)
        temp_report.replace(report)
        print(json.dumps({'id': job['id'], 'status': record['status'], 'phase': record['phase']}, ensure_ascii=False), flush=True)
    failed = sum(r['status'] == 'failed' for r in results)
    print(json.dumps({'report': str(report), 'jobs': len(results), 'failed': failed}, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        raise SystemExit(main())
    except (PrepareError, OSError, ValueError) as exc:
        print(json.dumps({'status': 'error', 'message': str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
