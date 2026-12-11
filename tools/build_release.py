#!/usr/bin/env python3
"""Build the Quirewise release artifacts (native or full flavor).

Outputs, under ``dist/<version>/<platform>/`` (full flavor adds ``full/``):

* ``cli/quirewise-<version>-<platform>.zip``
* ``c/quirewise-c-sdk-<version>-<platform>.zip``
* ``python/quirewise-<version>-py3-none-<wheel-platform>.whl``
* ``zig/quirewise-zig-<version>-<platform>.zip``
* ``SHA256SUMS``, ``manifest.json``, ``sbom.cdx.json``

Full flavor links the absorbed source packages and registers all 63 providers
in the C API shim.

The script never modifies the Quirewise source workspace. It is intentionally
CLI/OS-agnostic where possible; the current supported build host is the one the
workspace is developed on.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform as host_platform
import shutil
import stat
import subprocess
import sys
import re
import zipfile
from pathlib import Path

from release_python import ensure_python, select_python

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
# Reproducible wheels: fixed archive timestamps and hash seed.
os.environ.setdefault("SOURCE_DATE_EPOCH", "315532800")
os.environ.setdefault("PYTHONHASHSEED", "0")
NATIVE_PACKAGES = ["quirewise-types", "quirewise-core", "quirewise-deflate",
                   "quirewise-lzma", "quirewise-crypto",
                   "quirewise-charset",
                   "quirewise-jbig2", "quirewise-png",
                   "quirewise-ccitt", "quirewise-jpeg", "quirewise-bzip2",
                   "quirewise-jp2",
                   "quirewise-txt", "quirewise-pdf", "quirewise-pdf-view",
                   "quirewise-pdf-render", "quirewise-pdf-raster",
                   "quirewise-office", "quirewise-ebook"]
BRIDGE_PACKAGES = [
    "quirewise-image", "quirewise-data",
    "quirewise-archive",
    "quirewise-page", "quirewise-pdg", "quirewise-vector",
    "quirewise-media",
]
FIXED_DATE = (1980, 1, 1, 0, 0, 0)


def run(command: list[str], cwd: Path | None = None, input_text: str | None = None,
        env: dict | None = None):
    print("+", " ".join(command))
    subprocess.run(command, cwd=cwd, input=input_text, text=True,
                   env=env, check=True,
                   stdin=subprocess.DEVNULL if input_text is None else None)


def platform_tag() -> str:
    system = host_platform.system().lower()
    machine = host_platform.machine().lower()
    arch = _normalize_arch(machine)
    if system == "windows":
        return f"win-{arch}"
    if system == "darwin":
        return f"macos-{arch}"
    return f"linux-{arch}"


def _normalize_arch(machine: str) -> str:
    machine = machine.lower()
    if machine in ("amd64", "x86_64"):
        return "x64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("armv7l", "armv7", "arm"):
        return "armv7"
    if machine in ("i386", "i686", "x86"):
        return "x86"
    return machine


def host_info() -> dict:
    system = host_platform.system().lower()
    arch = _normalize_arch(host_platform.machine())
    os_name = {"windows": "win", "darwin": "macos"}.get(system, "linux")
    return {
        "os": os_name,
        "arch": arch,
        "platform": f"{os_name}-{arch}",
        "cmake_system": {"win": "Windows", "macos": "Darwin"}.get(os_name, "Linux"),
        "processor": {"x64": "x86_64", "arm64": "aarch64", "armv7": "arm",
                      "riscv64": "riscv64", "x86": "i686"}.get(arch, arch),
        "exe_suffix": ".exe" if os_name == "win" else "",
        "wheel_platform": wheel_platform(),
        "zig_target": None,
    }


def target_info(triple: str) -> dict:
    parts = triple.split("-")
    arch_raw = parts[0]
    os_raw = parts[1] if len(parts) > 1 else ""
    abi = parts[2] if len(parts) > 2 else ""
    arch = {"x86_64": "x64", "aarch64": "arm64", "arm": "armv7",
            "riscv64": "riscv64", "x86": "x86"}.get(arch_raw, arch_raw)
    os_name = {"windows": "win", "linux": "linux", "macos": "macos"}.get(os_raw, os_raw)
    platform = f"{os_name}-{arch}"
    if os_name == "win":
        wheel = {"x64": "win_amd64", "arm64": "win_arm64",
                 "x86": "win32"}.get(arch, f"win_{arch}")
    elif os_name == "macos":
        wheel = ("macosx_11_0_arm64" if arch == "arm64"
                 else "macosx_10_9_x86_64")
    else:
        prefix = "musllinux_1_2" if "musl" in abi else "manylinux_2_17"
        suffix = {"x64": "x86_64", "arm64": "aarch64", "armv7": "armv7l",
                  "riscv64": "riscv64"}.get(arch, arch)
        wheel = f"{prefix}_{suffix}"
    return {
        "os": os_name,
        "arch": arch,
        "platform": platform,
        "cmake_system": {"win": "Windows", "macos": "Darwin"}.get(os_name, "Linux"),
        "processor": {"x64": "x86_64", "arm64": "aarch64", "armv7": "arm",
                      "riscv64": "riscv64", "x86": "i686"}.get(arch, arch),
        "exe_suffix": ".exe" if os_name == "win" else "",
        "wheel_platform": wheel,
        "zig_target": triple,
    }


def create_zig_tool(build_dir: Path, name: str, arguments: list[str]) -> Path:
    zig = shutil.which("zig") or "zig"
    build_dir.mkdir(parents=True, exist_ok=True)
    joined = " ".join(arguments)
    if os.name == "nt":
        wrapper = build_dir / f"{name}.cmd"
        wrapper.write_text(
            f'@echo off\r\n"{zig}" {joined} %*\r\n', encoding="ascii")
    else:
        wrapper = build_dir / name
        wrapper.write_text(
            f'#!/bin/sh\nexec "{zig}" {joined} "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
    return wrapper


def create_zig_wrapper(build_dir: Path, triple: str) -> Path:
    return create_zig_tool(build_dir, "zigcc", ["cc", "-target", triple])


def check_binary_magic(path: Path, os_name: str) -> None:
    data = path.read_bytes()[:4]
    if os_name == "win":
        valid = data[:2] == b"MZ"
    elif os_name == "macos":
        valid = data[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe",
                             b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca")
    else:
        valid = data == b"\x7fELF"
    if not valid:
        raise SystemExit(f"{path} is not a {os_name} executable")


def wheel_platform() -> str:
    tag = platform_tag()
    if tag.startswith("win"):
        return "win_amd64" if tag.endswith("x64") else "win32"
    if tag.startswith("macos"):
        return ("macosx_11_0_arm64" if tag.endswith("arm64")
                else "macosx_10_9_x86_64")
    arch = tag.split("-", 1)[1]
    suffix = {"x64": "x86_64", "arm64": "aarch64", "armv7": "armv7l",
              "riscv64": "riscv64"}.get(arch, arch)
    return f"manylinux_2_28_{suffix}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_zip(target: Path, entries: dict[str, bytes]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            executable = name == "quirewise" or name.endswith("/quirewise")
            info.external_attr = (stat.S_IFREG |
                                  (0o755 if executable else 0o644)) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, entries[name])


def collect_tree(directory: Path, prefix: str = "") -> dict[str, bytes]:
    entries: dict[str, bytes] = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            relative = path.relative_to(directory).as_posix()
            entries[f"{prefix}{relative}" if prefix else relative] = path.read_bytes()
    return entries


def find_ar() -> str:
    found = shutil.which("ar")
    if found:
        return found
    compiler = shutil.which("cc") or shutil.which("gcc")
    if compiler:
        try:
            candidate = subprocess.check_output(
                [compiler, "-print-prog-name=ar"], text=True).strip()
            if candidate and Path(candidate).exists():
                return candidate
        except subprocess.CalledProcessError:
            pass
    raise SystemExit("cannot locate `ar` (install binutils or set AR)")


def merge_archives(output: Path, libraries: list[Path], workdir: Path) -> None:
    """Merges static archives into one archive (libtool on macOS)."""
    output = output.resolve()
    libraries = [library.resolve() for library in libraries]
    workdir = workdir.resolve()
    if sys.platform == "darwin":
        workdir.mkdir(parents=True, exist_ok=True)
        if output.exists():
            output.unlink()
        subprocess.run(["xcrun", "libtool", "-static", "-o", str(output)]
                       + [str(library) for library in libraries],
                       check=True, cwd=workdir)
        return
    workdir.mkdir(parents=True, exist_ok=True)
    script_path = workdir / "merge.mri"
    lines = [f"create {output.as_posix()}"]
    lines += [f"addlib {library.as_posix()}" for library in libraries]
    lines += ["save", "end"]
    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with script_path.open("r", encoding="utf-8") as script:
        subprocess.run([find_ar(), "-M"], stdin=script, check=True, cwd=workdir)


def main() -> int:
    ensure_python(str(Path(__file__)), sys.argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path,
                        default=ROOT.parent / "Quirewise")
    parser.add_argument("--build-dir", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--skip-python", action="store_true")
    parser.add_argument("--skip-zig", action="store_true")
    parser.add_argument("--cli-only", action="store_true",
                        help="build and package only the CLI executable")
    parser.add_argument("--zig-target", default=None,
                        help="Zig target triple, e.g. x86_64-linux-musl")
    parser.add_argument("--platform", default=None,
                        help="artifact platform tag, e.g. linux-arm64")
    parser.add_argument("--flavor", choices=["native", "full"], default="native")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    build_dir = (args.build_dir if args.build_dir is not None
                 else ROOT / ".dist-build" / args.flavor).resolve()
    host = host_info()
    info = target_info(args.zig_target) if args.zig_target else host
    platform_name = args.platform or info["platform"]
    cross = bool(args.zig_target) and (
        info["os"] != host["os"] or info["arch"] != host["arch"])
    full = args.flavor == "full"
    output = (args.out or
              ROOT / "dist" / VERSION / platform_name / ("full" if full else ""))
    output = output.resolve()
    expected_providers = (63 if (workspace / "libraries" / "quirewise-pdg").exists()
                          else 62) if full else 14
    if not (workspace / "libraries" / "quirewise-core").exists():
        raise SystemExit(f"not a Quirewise workspace: {workspace}")

    print(f"Quirewise {VERSION} ({platform_name}, {args.flavor}"
          f"{', zig ' + args.zig_target if args.zig_target else ''}"
          f"{', cross' if cross else ''}) -> {output}")
    build_dir.mkdir(parents=True, exist_ok=True)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- build --
    cmake_configure = [
        "cmake", "-S", str(ROOT / "build"), "-B", str(build_dir), "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DQUIREWISE_WORKSPACE={workspace.as_posix()}",
        f"-DQUIREWISE_FLAVOR={args.flavor}",
        f"-DQUIREWISE_PRODUCT_VERSION={VERSION}",
    ]
    if args.zig_target:
        wrapper = create_zig_wrapper(build_dir, args.zig_target)
        ar_tool = create_zig_tool(build_dir, "zigar", ["ar"])
        ranlib_tool = create_zig_tool(build_dir, "zigranlib", ["ranlib"])
        cmake_configure += [
            f"-DCMAKE_C_COMPILER={wrapper.as_posix()}",
            f"-DCMAKE_AR={ar_tool.as_posix()}",
            f"-DCMAKE_RANLIB={ranlib_tool.as_posix()}",
            f"-DCMAKE_SYSTEM_NAME={info['cmake_system']}",
            f"-DCMAKE_SYSTEM_PROCESSOR={info['processor']}",
            "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
        ]
    run(cmake_configure)
    if args.cli_only:
        run(["cmake", "--build", str(build_dir), "--target", "quirewise"])
    else:
        run(["cmake", "--build", str(build_dir)])
    if not args.skip_tests and not cross:
        run(["ctest", "--test-dir", str(build_dir), "--output-on-failure"])

    cli_binary = build_dir / "quirewise-cli" / ("quirewise" + info["exe_suffix"])
    if not cli_binary.exists():
        raise SystemExit(f"CLI binary missing: {cli_binary}")
    check_binary_magic(cli_binary, info["os"])
    if cross:
        providers = None
        provider_count = expected_providers
        print("cross target: skipping runtime provider check")
    else:
        providers = subprocess.check_output([str(cli_binary), "--providers"],
                                            text=True, encoding="utf-8")
        provider_count = len(json.loads(providers)["providers"])
        if provider_count != expected_providers:
            raise SystemExit(
                f"{args.flavor} flavor expected {expected_providers} providers, "
                f"got {provider_count}")

    license_text = (workspace / "LICENSE").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # ------------------------------------------------------------------ CLI --
    cli_entries = {
        cli_binary.name: cli_binary.read_bytes(),
        "LICENSE": license_text.encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }
    if providers is not None:
        cli_entries["providers.json"] = providers.encode("utf-8")
    cli_zip = output / "cli" / f"quirewise-{VERSION}-{platform_name}.zip"
    write_zip(cli_zip, cli_entries)


    if not args.cli_only:
        # -------------------------------------------------------------- C SDK ----
        install_dir = build_dir / "install"
        if install_dir.exists():
            shutil.rmtree(install_dir)
        run(["cmake", "--install", str(build_dir), "--prefix", str(install_dir)])
        c_entries = collect_tree(install_dir)
        c_entries["LICENSE"] = license_text.encode("utf-8")
        c_entries["README.md"] = readme.encode("utf-8")
        pkgconfig = (
            "prefix=${pcfiledir}/../..\n"
            "exec_prefix=${prefix}\n"
            "libdir=${prefix}/lib\n"
            "includedir=${prefix}/include\n\n"
            "Name: quirewise\n"
            "Description: Quirewise document conversion toolkit\n"
            f"Version: {VERSION}\n"
            "Libs: -L${libdir} -lquirewise_txt -lquirewise_pdf "
            "-lquirewise_pdf_view -lquirewise_pdf_raster -lquirewise_office -lquirewise_ebook -lquirewise_core\n"
            "Cflags: -I${includedir}\n"
        )
        c_entries["lib/pkgconfig/quirewise.pc"] = pkgconfig.encode("utf-8")
        for path in sorted((ROOT / "packaging" / "c" / "consumer").iterdir()):
            if path.is_file():
                c_entries[f"examples/consumer/{path.name}"] = path.read_bytes()
        c_zip = output / "c" / f"quirewise-c-sdk-{VERSION}-{platform_name}.zip"
        write_zip(c_zip, c_entries)

        # --------------------------------------------------------------- Python --
        wheel_path: Path | None = None
        if not args.skip_python and not cross:
            python_stage = build_dir / "python-stage"
            if python_stage.exists():
                shutil.rmtree(python_stage)
            shutil.copytree(ROOT / "packaging" / "python", python_stage)
            pyproject = python_stage / "pyproject.toml"
            text = pyproject.read_text(encoding="utf-8")
            text = re.sub(r'^version = "[^"]+"',
                          f'version = "{VERSION}"', text, count=1, flags=re.M)
            pyproject.write_text(text, encoding="utf-8")
            for junk in ("dist", "build", "__pycache__"):
                for path in python_stage.rglob(junk):
                    shutil.rmtree(path, ignore_errors=True)
            native_dir = python_stage / "src" / "quirewise" / "_native"
            native_dir.mkdir(parents=True, exist_ok=True)
            dll = build_dir / "libquirewise_capi.dll"
            if not dll.exists():
                dll = build_dir / "libquirewise_capi.so"
            if not dll.exists():
                dll = build_dir / "libquirewise_capi.dylib"
            if not dll.exists():
                raise SystemExit("the capi shared library was not built")
            shutil.copy2(dll, native_dir / ("quirewise_capi.dll" if os.name == "nt"
                                            else dll.name))
            wheel_env = os.environ.copy()
            wheel_env["QUIREWISE_WHEEL_PLATFORM"] = info["wheel_platform"]
            run([sys.executable, "-m", "build", "--wheel", "--no-isolation"],
                cwd=python_stage, env=wheel_env)
            wheels = sorted((python_stage / "dist").glob("*.whl"))
            if not wheels:
                raise SystemExit("wheel build produced no output")
            wheel_path = output / "python" / wheels[0].name
            wheel_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(wheels[0], wheel_path)

        # ------------------------------------------------------------------ Zig --
        zig_zip: Path | None = None
        if not args.skip_zig and not cross:
            zig_stage = build_dir / "zig-stage"
            if zig_stage.exists():
                shutil.rmtree(zig_stage)
            shutil.copytree(ROOT / "packaging" / "zig", zig_stage,
                            ignore=shutil.ignore_patterns(".zig-cache", "zig-out"))
            libraries = sorted(
                path for path in build_dir.rglob("libquirewise*.a")
                if path.name != "libquirewise_capi.dll.a")
            if not libraries:
                raise SystemExit("no static provider libraries were built")
            for library in libraries:
                if not library.exists():
                    raise SystemExit(f"static library missing: {library}")
            merged = zig_stage / "lib" / "quirewise_capi.a"
            merged.parent.mkdir(parents=True, exist_ok=True)
            merge_archives(merged, libraries, build_dir / "merge")
            for path in sorted((ROOT / "packaging" / "zig" / "include").iterdir()):
                if path.is_file():
                    shutil.copy2(path, zig_stage / "include" / path.name)
            zig_zip = output / "zig" / f"quirewise-zig-{VERSION}-{platform_name}.zip"
            write_zip(zig_zip, collect_tree(zig_stage))

    # ------------------------------------------------------------ checksums --
    artifacts = [
        path for path in sorted(output.rglob("*"))
        if path.is_file() and path.name not in
        {"SHA256SUMS", "manifest.json", "sbom.cdx.json", "publish-plan.json"}
        and (full or path.relative_to(output).parts[0] != "full")
    ]
    sums_lines = [f"{sha256(path)}  {path.relative_to(output).as_posix()}\n"
                  for path in artifacts]
    (output / "SHA256SUMS").write_text("".join(sums_lines), encoding="utf-8")

    packages = NATIVE_PACKAGES + (
        BRIDGE_PACKAGES + ["quirewise-xps"] if full else [])
    components = {}
    for package in packages + ["quirewise-cli"]:
        directory = workspace / "libraries" / package
        if (directory / ".git").exists():
            components[package] = subprocess.check_output(
                ["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()
    manifest = {
        "product": "quirewise",
        "version": VERSION,
        "flavor": args.flavor,
        "platform": platform_name,
        "target": args.zig_target or "host",
        "compiler": "zig cc" if args.zig_target else "host cc",
        "protocol": {"capi": 1, "ir_schema": "1.0"},
        "providers": provider_count,
        "providers_verified": not cross,
        "components": components,
        "artifacts": [
            {"path": path.relative_to(output).as_posix(), "sha256": sha256(path),
             "size": path.stat().st_size}
            for path in artifacts
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {"component": {
            "type": "application", "name": "quirewise", "version": VERSION}},
        "components": [
            {"type": "library", "name": package, "version": VERSION,
             "licenses": [{"license": {"id": "MIT"}}],
             "purl": f"pkg:generic/{package}@{VERSION}"}
            for package in packages
        ],
    }
    (output / "sbom.cdx.json").write_text(
        json.dumps(sbom, indent=2) + "\n", encoding="utf-8")

    print("\nArtifacts:")
    for path in sorted(output.rglob("*")):
        if path.is_file():
            print(f"  {path.relative_to(output)}  ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())





