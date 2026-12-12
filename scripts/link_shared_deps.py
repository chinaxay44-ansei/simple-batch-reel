#!/usr/bin/env python3
"""Link an exactly locked project to an existing, immutable shared profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def digest(path):
    # Git checkouts may change CRLF/LF without changing the lock contents.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def requirements(path):
    package = json.loads(path.read_text(encoding="utf-8"))
    return {key: package.get(key, {}) for key in
            ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--shared-root", required=True, type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    profiles = args.shared_root.resolve() / "profiles"
    manifest, lock, target = project / "package.json", project / "package-lock.json", project / "node_modules"
    if not manifest.is_file() or not lock.is_file():
        parser.error("Project requires package.json and package-lock.json")
    if os.path.lexists(target):
        parser.error("node_modules already exists; preserve it and do not replace it")
    root = json.loads(lock.read_text(encoding="utf-8")).get("packages", {}).get("", {})
    for key, value in requirements(manifest).items():
        if value != root.get(key, {}):
            parser.error("Project manifest and lock disagree: " + key)
    if not profiles.is_dir():
        parser.error("Shared profiles directory does not exist")
    for profile in sorted(profiles.iterdir()):
        pm, pl, modules = profile / "package.json", profile / "package-lock.json", profile / "node_modules"
        if not (pm.is_file() and pl.is_file() and (modules / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")).is_file()):
            continue
        if digest(lock) != digest(pl) or requirements(manifest) != requirements(pm):
            continue
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(modules.resolve())], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        else:
            target.symlink_to(modules.resolve(), target_is_directory=True)
        print("Linked project to profile:", profile.name)
        print("Do not run npm install, npm ci, or modify node_modules in this project.")
        return 0
    print("No exact lockfile and dependency match; retain an independent install or create a new versioned profile.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
