#!/usr/bin/env python3
"""Build a developer full-flavor CLI (63 providers) from the source workspace.

This is **not** a release flavor. It builds the 63-provider CLI from the
15 absorbed source packages; no legacy tree or vendored archive is used.

Output:
  dist/<version>/<platform>/full-dev/quirewise-full-dev-<version>-<platform>.zip
  dist/<version>/<platform>/full-dev/manifest.json
"""

from __future__ import annotations

import argparse
import json
import os
import platform as host_platform
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
FIXED_DATE = (1980, 1, 1, 0, 0, 0)

NATIVE = {
    "CORE": "quirewise-core",
    "JBIG2": "quirewise-jbig2",
    "CCITT": "quirewise-ccitt",
    "TYPES": "quirewise-types",
    "DEFLATE": "quirewise-deflate",
    "LZMA": "quirewise-lzma",
    "CRYPTO": "quirewise-crypto",
    "CHARSET": "quirewise-charset",
    "PNG": "quirewise-png",
    "JP2": "quirewise-jp2",
    "JPEG": "quirewise-jpeg",
    "BZIP2": "quirewise-bzip2",
    "TXT": "quirewise-txt",
    "PDF": "quirewise-pdf",
    "OFFICE": "quirewise-office",
    "EBOOK": "quirewise-ebook",
}
BRIDGES = {
    "IMAGE": "quirewise-image",
    "DATA": "quirewise-data",
    "ARCHIVE": "quirewise-archive",
    "PAGE": "quirewise-page",
    "PDG": "quirewise-pdg",
    "VECTOR": "quirewise-vector",
    "MEDIA": "quirewise-media",
}
IN_TREE = {"XPS": "quirewise-xps"}


def platform_tag() -> str:
    system = host_platform.system().lower()
    machine = host_platform.machine().lower()
    arch = "x64" if machine in ("amd64", "x86_64") else machine
    if system == "windows":
        return f"win-{arch}"
    if system == "darwin":
        return f"macos-{arch}"
    return f"linux-{arch}"


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=cwd, check=True)


def write_zip(target: Path, entries: dict[str, bytes]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, entries[name])


def verify_binary(binary: Path, workspace: Path) -> dict:
    version = subprocess.check_output([str(binary), "--version"], text=True,
                                      encoding="utf-8").strip()
    providers_text = subprocess.check_output([str(binary), "--providers"],
                                             text=True, encoding="utf-8")
    providers = json.loads(providers_text)
    count = len(providers.get("providers", []))
    expected = 63 if (workspace / "libraries" / "quirewise-pdg").exists() else 62
    if count != expected:
        raise SystemExit(f"expected {expected} providers, got {count}")
    fixture = workspace / "libraries" / "quirewise-conformance" / "corpus" / \
        "ci" / "archive" / "sample.zip"
    archive_ok = False
    if fixture.is_file():
        with tempfile.TemporaryDirectory(prefix="quirewise-full-dev-") as temp:
            output = Path(temp) / "archive.json"
            subprocess.run([str(binary), "read", str(fixture), "--format",
                            "zip", "--json", "-o", str(output), "--overwrite"],
                           check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            document = json.loads(output.read_text(encoding="utf-8"))
            text = json.dumps(document)
            archive_ok = '"type": "table"' in text or '"table"' in text
        if not archive_ok:
            raise SystemExit("archive provider did not produce a table")
    page_pages = 0
    page_fixture = workspace / "libraries" / "quirewise-pdg" / "tests" / \
        "fixtures" / "book"
    if page_fixture.is_dir():
        metadata = json.loads(subprocess.check_output(
            [str(binary), "read", str(page_fixture), "--format", "pdg",
             "--metadata"], text=True, encoding="utf-8"))
        page_pages = int(metadata.get("page_count", 0))
        if page_pages != 3:
            raise SystemExit(f"PDG book expected 3 pages, got {page_pages}")
    comic_ok = False
    comic = workspace / "libraries" / "quirewise-conformance" / "corpus" / \
        "ci" / "comic" / "sample.cbz"
    if comic.is_file():
        subprocess.run([str(binary), "read", str(comic), "--format", "cbz",
                        "--metadata"], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        comic_ok = True
    subtitle_ok = False
    subtitle = workspace / "libraries" / "quirewise-conformance" / "corpus" / \
        "ci" / "subtitle" / "basic.srt"
    if subtitle.is_file():
        text = subprocess.check_output(
            [str(binary), "read", str(subtitle), "--format", "srt",
             "--text"], text=True, encoding="utf-8")
        subtitle_ok = bool(text.strip())
        if not subtitle_ok:
            raise SystemExit("subtitle provider produced no text")
    image_ok = False
    image = workspace / "libraries" / "quirewise-conformance" / "corpus" / \
        "ci" / "image" / "test4x3.png"
    if image.is_file():
        subprocess.run([str(binary), "read", str(image), "--format", "png",
                        "--metadata"], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        image_ok = True
    text_ok = False
    text_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "text" / "basic.rtf"
    if text_fixture.is_file():
        text = subprocess.check_output(
            [str(binary), "read", str(text_fixture), "--format", "rtf",
             "--text"], text=True, encoding="utf-8")
        text_ok = bool(text.strip())
        if not text_ok:
            raise SystemExit("text provider produced no text")
    data_ok = False
    data_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "data" / "basic.json"
    if data_fixture.is_file():
        subprocess.run([str(binary), "read", str(data_fixture), "--format",
                        "json", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        data_ok = True
    vector_ok = False
    vector_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "vector" / "sample.svg"
    if vector_fixture.is_file():
        subprocess.run([str(binary), "read", str(vector_fixture), "--format",
                        "svg", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vector_ok = True
    sheet_ok = False
    sheet_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "spreadsheet" / "merged.xls"
    if sheet_fixture.is_file():
        subprocess.run([str(binary), "read", str(sheet_fixture), "--format",
                        "xls", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sheet_ok = True
    mdx_ok = False
    mdx_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "ebook" / "tiny.mdx"
    if mdx_fixture.is_file():
        subprocess.run([str(binary), "read", str(mdx_fixture), "--format",
                        "mdx", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        mdx_ok = True
    eml_ok = False
    eml_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "office" / "attachments.eml"
    if eml_fixture.is_file():
        subprocess.run([str(binary), "read", str(eml_fixture), "--format",
                        "eml", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        eml_ok = True
    audio_ok = False
    audio_fixture = workspace / "libraries" / "quirewise-conformance" / \
        "corpus" / "ci" / "audio" / "sample.wav"
    if audio_fixture.is_file():
        subprocess.run([str(binary), "read", str(audio_fixture), "--format",
                        "wav", "--metadata"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio_ok = True
    return {"version": version, "providers": count,
            "archive_table": archive_ok, "pdg_book_pages": page_pages,
            "comic_read": comic_ok, "subtitle_read": subtitle_ok,
            "image_read": image_ok, "text_read": text_ok,
            "data_read": data_ok, "vector_read": vector_ok,
            "spreadsheet_read": sheet_ok, "mdx_read": mdx_ok,
            "eml_read": eml_ok, "audio_read": audio_ok}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path,
                        default=ROOT.parent / "Quirewise")
    parser.add_argument("--build-dir", type=Path,
                        default=ROOT / ".dist-build" / "full-dev")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    libraries = workspace / "libraries"
    if not (libraries / "quirewise-cli").is_dir():
        raise SystemExit(f"not a Quirewise workspace: {workspace}")
    if not all((libraries / package).is_dir()
               for package in NATIVE.values()):
        raise SystemExit("native source tree is incomplete")

    platform_name = platform_tag()
    output = (args.out or
              ROOT / "dist" / "full-dev" / VERSION / platform_name).resolve()
    build_dir = args.build_dir.resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    configure = [
        "cmake", "-S", str(libraries / "quirewise-cli"), "-B", str(build_dir),
        "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
    ]
    for key, package in {**NATIVE, **BRIDGES, **IN_TREE}.items():
        configure.append(
            f"-DQUIREWISE_{key}_SOURCE_DIR={(libraries / package).as_posix()}")
    run(configure)
    run(["cmake", "--build", str(build_dir)])

    binary = build_dir / ("quirewise.exe" if os.name == "nt" else "quirewise")
    if not binary.exists():
        raise SystemExit(f"CLI binary missing: {binary}")
    providers_text = subprocess.check_output(
        [str(binary), "--providers"], text=True, encoding="utf-8")
    providers = json.loads(providers_text)
    count = len(providers.get("providers", []))
    expected = 63 if (workspace / "libraries" / "quirewise-pdg").exists() else 62
    if count != expected:
        raise SystemExit(f"expected {expected} providers, got {count}")
    verification = verify_binary(binary, workspace)

    license_text = (workspace / "LICENSE").read_text(encoding="utf-8")
    readme = (
        "# Quirewise full-dev CLI\n\n"
        f"Version {VERSION}, {count} providers.\n\n"
        "This is a developer artifact built from the 15 source packages. "
        "See docs/FULL_FLAVOR.md.\n"
    )
    entries = {
        binary.name: binary.read_bytes(),
        "LICENSE": license_text.encode("utf-8"),
        "README.md": readme.encode("utf-8"),
        "providers.json": providers_text.encode("utf-8"),
    }
    archive = output / f"quirewise-full-dev-{VERSION}-{platform_name}.zip"
    write_zip(archive, entries)
    manifest = {
        "product": "quirewise",
        "version": VERSION,
        "flavor": "full-dev",
        "platform": platform_name,
        "providers": count,
        "requires": "source workspace packages only",
        "releasable": False,
        "blockers": ["no C SDK/Python/Zig artifact for full-dev"],
        "artifact": archive.name,
        "size": archive.stat().st_size,
        "verified": verification,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"full-dev: {count} providers -> {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())






