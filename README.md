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

The full workspace (63 providers) is the *full flavor*, built from the 16
absorbed source packages. The package inventory is in
[`docs/FULL_FLAVOR.md`](docs/FULL_FLAVOR.md).

## Status

- Remote: **`https://github.com/Quirewise/quirewise-dist`**. `release-build`
  builds native/full artifacts on Windows; `zig-release` cross-compiles the
  native CLI for Linux x86_64/aarch64/armv7/riscv64, Windows x86_64/aarch64 and
  macOS x86_64, and creates the GitHub Release on a `v*` tag.
- `VERSION` is **0.9.0**. Native CLI builds use Zig 0.16 as the C compiler
  (`zig cc`), so no host C toolchain is required for the cross targets. The full
  63-provider flavor is built for Windows x64 with the private PDG package.
- The Windows x64 native/full payloads (CLI, C SDK, Python wheel, Zig package)
  are reproducible on a Windows host; the cross matrix ships CLI zips.

## Prerequisites

- CMake ≥ 3.21, Ninja, Python ≥ 3.9 with `build` and `wheel`, and Zig 0.16.
- Zig is the C compiler for release builds (`--zig-target`); a host
  `ar` is only needed for the merged Zig archive.
- A Quirewise source workspace with the 16 absorbed packages (no legacy tree,
  no vendor directory). The full flavor additionally needs `quirewise-pdg`.

## Build

```powershell
python tools/build_release.py --workspace ..\Quirewise --zig-target x86_64-windows-gnu --platform win-x64
```

Outputs land in `dist/<version>/<platform>/`. Full flavor (63 providers) is an
optional separate directory:

```powershell
python tools/build_release.py --workspace ..\Quirewise --flavor full `
  --zig-target x86_64-windows-gnu --platform win-x64 --build-dir .dist-build-full
# -> dist/<version>/<platform>/full/
```

Cross-compiled CLI-only builds (used by the CI matrix):

```powershell
python tools/build_release.py --workspace ..\Quirewise --flavor native `
  --zig-target x86_64-linux-musl --platform linux-x64 --cli-only --skip-tests
```

Useful flags:

```powershell
--zig-target TARGET  # Zig triple, e.g. aarch64-windows-gnu
--platform NAME      # artifact tag, e.g. win-arm64
--cli-only           # build/package only the CLI zip
--skip-tests         # skip CTest (cross targets skip automatically)
--skip-python        # skip the wheel
--skip-zig           # skip the Zig package
--build-dir DIR      # build tree (default .dist-build)
```

## Verify

```powershell
python tools/verify_release.py --artifacts dist\0.9.0\win-x64
```

The verifier treats each artifact as a user would: it runs the CLI, builds the
C example consumer against the SDK, installs the wheel in a fresh virtual
environment and runs `zig build test`.

## Publish (dry-run)

```powershell
python tools/publish.py --artifacts dist\0.9.0\win-x64 --dry-run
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

Builds a 63-provider CLI from the 16 absorbed source packages. No legacy or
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
