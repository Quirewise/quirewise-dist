#!/usr/bin/env python3
"""Validate a built release directory and produce a publishing plan.

This repository has no remote yet, so the only supported mode is ``--dry-run``:
it verifies manifest/checksums and writes ``publish-plan.json`` describing the
tag, assets and upload/verification steps. Nothing is uploaded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message: str) -> None:
    raise SystemExit(message)


def read_sums(path: Path) -> dict[str, str]:
    sums: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        sums[name.strip()] = digest.strip().lower()
    return sums


def check_checksums(artifacts: Path) -> dict[str, str]:
    sums = read_sums(artifacts / "SHA256SUMS")
    for name, expected in sums.items():
        target = artifacts / name
        if not target.exists():
            fail(f"SHA256SUMS lists a missing file: {name}")
        actual = sha256(target)
        if actual != expected:
            fail(f"hash mismatch for {name}: {actual} != {expected}")
    return sums


def check_manifest(artifacts: Path) -> dict:
    manifest = json.loads((artifacts / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != VERSION:
        fail(f"manifest version {manifest.get('version')} != VERSION {VERSION}")
    if manifest.get("platform") != artifacts.name:
        fail(f"manifest platform {manifest.get('platform')} != {artifacts.name}")
    for item in manifest.get("artifacts", []):
        target = artifacts / item["path"]
        if not target.exists():
            fail(f"manifest lists a missing artifact: {item['path']}")
        if target.stat().st_size != item["size"]:
            fail(f"size mismatch for {item['path']}")
        if sha256(target) != item["sha256"]:
            fail(f"hash mismatch for {item['path']}")
    return manifest


def git_remotes() -> list[str]:
    try:
        output = subprocess.check_output(
            ["git", "-C", str(ROOT), "remote", "-v"], text=True).strip()
    except subprocess.CalledProcessError:
        return []
    return [line for line in output.splitlines() if line.strip()]


def content_type(name: str) -> str:
    if name.endswith(".zip"):
        return "application/zip"
    if name.endswith(".whl"):
        return "application/zip"
    if name.endswith(".json"):
        return "application/json"
    return "application/octet-stream"


def build_plan(artifacts: Path, manifest: dict, sums: dict[str, str]) -> dict:
    assets = []
    for path in sorted(artifacts.rglob("*")):
        if not path.is_file() or path.name == "publish-plan.json":
            continue
        relative = path.relative_to(artifacts).as_posix()
        assets.append({
            "name": relative,
            "size": path.stat().st_size,
            "sha256": sums.get(relative, sha256(path)),
            "content_type": content_type(path.name),
        })
    tag = f"v{VERSION}"
    return {
        "mode": "dry-run",
        "product": manifest.get("product"),
        "version": VERSION,
        "platform": artifacts.name,
        "flavor": manifest.get("flavor"),
        "tag": tag,
        "release_title": f"Quirewise {VERSION} (native, {artifacts.name})",
        "assets": assets,
        "steps": [
            f"create annotated tag {tag} on the source workspace commit",
            "create the release and upload assets in the listed order",
            "download each asset and compare SHA-256 with this plan",
            "publish the wheel to PyPI (trusted publishing) when configured",
            "update the Zig package index with the release URL + hash",
            "update README/docs download links and the evidence report",
        ],
        "remotes": git_remotes(),
        "blocked": ["no remote is configured in quirewise-dist"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true",
                        help="required while no remote is configured")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    artifacts = args.artifacts.resolve()
    if not artifacts.is_dir():
        fail(f"not a directory: {artifacts}")
    if not args.dry_run:
        fail("publishing is disabled: no remote is configured; use --dry-run")
    if git_remotes():
        fail("a remote is configured; refuse to dry-run over a real release")

    check_checksums(artifacts)
    manifest = check_manifest(artifacts)
    plan = build_plan(artifacts, manifest, read_sums(artifacts / "SHA256SUMS"))
    output = args.out or (artifacts / "publish-plan.json")
    output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"checked {len(plan['assets'])} assets for {plan['tag']} ({plan['platform']})")
    print(f"plan written to {output}")
    print("blocked: no remote configured; nothing was uploaded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
