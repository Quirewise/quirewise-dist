#!/usr/bin/env python3
"""Verify one Quirewise release directory as a user would.

Checks, independently for every artifact:

* CLI: `--version`, `--providers`, convert a text file to PDF, read it back.
* C SDK: configure/build the bundled consumer against the extracted prefix.
* Python: install the wheel in a fresh venv and call read/convert.
* Zig: run `zig build test` inside the extracted package.

Exit code 0 means every checked artifact passed. Missing optional toolchains
(Zig) are reported as skipped, not passed.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path

from release_python import ensure_python, select_python

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def run(command, cwd=None, check=True):
    print("+", " ".join(str(part) for part in command))
    completed = subprocess.run([str(part) for part in command], cwd=cwd,
                               text=True, capture_output=True)
    if check and completed.returncode != 0:
        if completed.stdout:
            print(completed.stdout)
        if completed.stderr:
            print(completed.stderr, file=sys.stderr)
        raise SystemExit(f"command failed ({completed.returncode}): "
                         f"{completed.args}")
    return completed


def extract(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as handle:
        for info in handle.infolist():
            path = Path(handle.extract(info, destination))
            mode = (info.external_attr >> 16) & 0o777
            if os.name != "nt" and not info.is_dir() and mode:
                os.chmod(path, mode)


def one(directory: Path, pattern: str) -> Path:
    matches = sorted(directory.glob(pattern))
    if not matches:
        raise SystemExit(f"missing {pattern} in {directory}")
    return matches[0]


def executable(root: Path, name: str) -> Path:
    for candidate in (root / name, root / f"{name}.exe"):
        if candidate.exists():
            return candidate
    raise SystemExit(f"missing executable {name} in {root}")


def write_sample(path: Path) -> None:
    path.write_text("Quirewise release verification.\nSecond line.\n",
                    encoding="utf-8")


def verify_cli(artifacts: Path, work: Path) -> None:
    archive = one(artifacts / "cli", "*.zip")
    destination = work / "cli"
    extract(archive, destination)
    cli = executable(destination, "quirewise")
    version = run([cli, "--version"]).stdout
    if VERSION not in version:
        raise SystemExit(f"CLI version mismatch: {version.strip()}")
    matrix = json.loads(run([cli, "--providers"]).stdout)
    if not matrix.get("providers"):
        raise SystemExit("CLI provider matrix is empty")
    sample = work / "sample.txt"
    write_sample(sample)
    output = work / "cli-output.pdf"
    run([cli, "convert", sample, "--to", "pdf", "-o", output, "--overwrite"])
    if output.read_bytes()[:4] != b"%PDF":
        raise SystemExit("CLI conversion did not produce a PDF")
    metadata = json.loads(run([cli, "read", output, "--metadata"]).stdout)
    if metadata.get("page_count", 0) < 1:
        raise SystemExit("CLI round-trip lost the page")
    print(f"  CLI ok ({len(matrix['providers'])} providers)")


def verify_c(artifacts: Path, work: Path) -> None:
    archive = one(artifacts / "c", "*.zip")
    destination = work / "c"
    extract(archive, destination)
    consumer = destination / "examples" / "consumer"
    if not (consumer / "CMakeLists.txt").exists():
        raise SystemExit("C SDK has no consumer example")
    build = work / "c-build"
    generator = ["-G", "Ninja"] if shutil.which("ninja") else []
    run(["cmake", "-S", consumer, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
         f"-DCMAKE_PREFIX_PATH={destination}", *generator])
    run(["cmake", "--build", build])
    binary = executable(build, "quirewise-consumer")
    sample = work / "sample.txt"
    if not sample.exists():
        write_sample(sample)
    output = run([binary, sample]).stdout
    if "format=txt" not in output:
        raise SystemExit(f"unexpected C consumer output: {output}")
    raster = executable(build, "quirewise-raster")
    cli_archive = artifacts / "cli" / "quirewise-cli"
    cli_zip = sorted((artifacts / "cli").glob("*.zip"))
    if raster.exists() and cli_zip:
        cli_dir = work / "cli-for-c"
        extract(cli_zip[0], cli_dir)
        cli = executable(cli_dir, "quirewise")
        pdf = work / "c-raster.pdf"
        run([cli, "convert", sample, "--to", "pdf", "-o", pdf, "--overwrite"])
        line = run([raster, pdf]).stdout
        if "raster=" not in line or "thumbnail=" not in line:
            raise SystemExit(f"unexpected raster output: {line}")
        print("  C SDK raster ok")
    else:
        print("  C SDK raster skipped (no raster binary or CLI)")
    print("  C SDK ok")


def verify_python(artifacts: Path, work: Path) -> None:
    wheel = one(artifacts / "python", "*.whl")
    environment = work / "venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    python = (environment / "Scripts" / "python.exe" if os.name == "nt"
              else environment / "bin" / "python")
    run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         wheel])
    script = work / "python-smoke.py"
    script.write_text(
        "import sys\n"
        "import quirewise\n"
        "assert quirewise.version(), 'missing version'\n"
        "assert quirewise.providers()['providers'], 'empty providers'\n"
        "doc = quirewise.read(sys.argv[1])\n"
        "assert doc['source']['format'] == 'txt', doc['source']['format']\n"
        "quirewise.convert(sys.argv[1], sys.argv[2])\n"
        "pdf = quirewise.open_pdf(sys.argv[2])\n"
        "page = pdf.rasterize(0, 0.5)\n"
        "assert page['width'] > 0 and page['height'] > 0, page\n"
        "assert len(page['pixels']) == page['bytes'], page\n"
        "assert page['bytes'] == page['width'] * page['height'] * 4, page\n"
        "vp = pdf.rasterize(0, 1.0, viewport=(0, 0, 10, 10))\n"
        "assert vp['width'] == 10 and vp['height'] == 10, vp\n"
        "tr = pdf.rasterize(0, 1.0, allow_truncated=True, max_pixels=8)\n"
        "assert tr['truncated'] and tr['height'] == 1, tr\n"
        "th = pdf.thumbnail(64, 64)\n"
        "assert 0 < th['width'] <= 64 and 0 < th['height'] <= 64, th\n"
        "assert th['bytes'] == th['width'] * th['height'] * 4, th\n"
        "assert quirewise.status_action(-11) == 'reduce_resource'\n"
        "assert quirewise.status_action(0) == 'none'\n"
        "pdf.close()\n"
        "print('python ok')\n",
        encoding="utf-8",
    )
    sample = work / "sample.txt"
    if not sample.exists():
        write_sample(sample)
    output = work / "python-output.pdf"
    run([python, script, sample, output])
    if output.read_bytes()[:4] != b"%PDF":
        raise SystemExit("python conversion did not produce a PDF")
    print("  Python wheel ok")


def verify_zig(artifacts: Path, work: Path) -> bool:
    archive = one(artifacts / "zig", "*.zip")
    if shutil.which("zig") is None:
        print("  Zig skipped (zig not installed)")
        return False
    destination = work / "zig"
    extract(archive, destination)
    run(["zig", "build", "test", "--summary", "all"], cwd=destination)
    print("  Zig package ok")
    return True


def main() -> int:
    ensure_python(str(Path(__file__)), sys.argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True,
                        help="dist/<version>/<platform> directory")
    parser.add_argument("--skip-cli", action="store_true")
    parser.add_argument("--skip-c", action="store_true")
    parser.add_argument("--skip-python", action="store_true")
    parser.add_argument("--skip-zig", action="store_true")
    args = parser.parse_args()

    artifacts = args.artifacts.resolve()
    if not artifacts.is_dir():
        raise SystemExit(f"not a directory: {artifacts}")
    print(f"Verifying {artifacts}")
    work = Path(tempfile.mkdtemp(prefix="quirewise-verify-"))
    try:
        if not args.skip_cli:
            verify_cli(artifacts, work)
        if not args.skip_c:
            verify_c(artifacts, work)
        if not args.skip_python:
            verify_python(artifacts, work)
        if not args.skip_zig:
            verify_zig(artifacts, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verification passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
