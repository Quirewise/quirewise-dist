# quirewise-dist

Local release repository for [Quirewise](https://github.com/Quirewise), the
pure-C11 document conversion toolkit. This repository builds, verifies and
packages the **native flavor** (core, TXT/HTML/Markdown, PDF, Office, ebook,
CLI) and publishes convenience packages:

| Artifact | What it contains |
|---|---|
| CLI zip | `quirewise` executable, `providers.json`, LICENSE, README |
| C SDK zip | headers, static libraries, CMake package configs, `quirewise.pc`, `quirewise_capi` DLL + example consumer |
| Python wheel | pure-Python ctypes binding + bundled `quirewise_capi` shared library (`py3-none-<platform>`) |
| Zig package | `build.zig`, `src/quirewise.zig`, header and a merged `lib/quirewise_capi.a` |
| Evidence | `SHA256SUMS`, `manifest.json`, CycloneDX `sbom.cdx.json` |

The full workspace (55 providers) is the *full flavor*, built from the 16
absorbed source packages. The package inventory is in
[`docs/FULL_FLAVOR.md`](docs/FULL_FLAVOR.md).

## Status

- Remote: **`https://github.com/Quirewise/quirewise-dist`**. The `release-build`
  CI workflow builds and verifies the native flavor (full when
  `WORKSPACE_TOKEN` is present). No GitHub Release is created and no artifact is
  uploaded without owner approval.
- `VERSION` is **0.5.0**. The source workspace has since completed the v0.6–v0.8
  milestones, so the committed release scripts and the local `dist/0.5.0`
  payload describe the 0.5.0 baseline; packaging a newer milestone requires a
  version decision.
- Supported build host: the platform where the source workspace is developed
  (Windows x64 + MinGW today). The scripts are written to be portable but the
  Linux/macOS artifacts have not been produced yet.

## Prerequisites

- CMake ≥ 3.21, Ninja, a C11 compiler (MinGW-w64 gcc or MSVC), Python ≥ 3.9
  with `build` and `wheel`, and Zig 0.16 for the Zig package.
- `ar` (binutils) for the merged Zig archive; CMake, Python and Zig otherwise.
- A Quirewise source workspace with the 16 absorbed packages (no legacy tree,
  no vendor directory).

## Build

```powershell
python tools/build_release.py --workspace ..\Quirewise
```

Outputs land in `dist/<version>/<platform>/`. Full flavor (55 providers) is an
optional separate directory:

```powershell
python tools/build_release.py --flavor full --build-dir .dist-build-full
# -> dist/<version>/<platform>/full/
```

Useful flags:

```powershell
--skip-tests     # skip CTest (not recommended)
--skip-python    # skip the wheel
--skip-zig       # skip the Zig package
--build-dir DIR  # build tree (default .dist-build)
```

## Verify

```powershell
python tools/verify_release.py --artifacts dist\0.5.0\win-x64
```

The verifier treats each artifact as a user would: it runs the CLI, builds the
C example consumer against the SDK, installs the wheel in a fresh virtual
environment and runs `zig build test`.

## Publish (dry-run)

```powershell
python tools/publish.py --artifacts dist\0.5.0\win-x64 --dry-run
```

It validates `manifest.json`/`SHA256SUMS`, then writes `publish-plan.json`
(tag, assets, upload and verification steps). Uploading is refused while no
remote is configured.

## Install

- **CLI**: unzip anywhere and run `quirewise.exe --version`.
- **C SDK**: point `CMAKE_PREFIX_PATH` at the extracted directory and
  `find_package(QuirewiseCore CONFIG REQUIRED)`; see `examples/consumer`.
- **Python**: `pip install quirewise-*.whl`.
- **Zig**: add the extracted directory as a package dependency and
  `@import("quirewise")`; run `zig build test` to check the archive.

## Full-dev (not a release)

```powershell
python tools/build_full_dev.py --workspace ..\Quirewise
```

Builds a 55-provider CLI from the 16 absorbed source packages. No legacy or
vendored tree is used. The packaged full release is produced by
`build_release.py --flavor full`; the remaining full gap is cross-platform CI. See [`docs/FULL_FLAVOR.md`](docs/FULL_FLAVOR.md).

## Layout

```text
build/            superbuild + C API shim (bundle/)
packaging/        per-artifact payloads (cli, c, python, zig)
tools/            build_release.py, verify_release.py
manifest/         component/version lock
docs/             install, artifact, versioning and release process notes
```

## License

MIT. Quirewise packages are MIT-licensed; the generated artifacts carry the
workspace LICENSE and the manifest lists component commits.
