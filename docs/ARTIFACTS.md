# 发布产物

每个 `dist/<version>/<platform>/` 目录包含对应 flavor 的产物与 `SHA256SUMS`、
`manifest.json`、`sbom.cdx.json`。

## 目录

| 目录 | 内容 |
|---|---|
| `cli/` | `quirewise` CLI zip（含 providers.json） |
| `c/` | C SDK zip（动态库、静态库、头文件、consumer 示例） |
| `python/` | Python wheel |
| `zig/` | Zig 包 zip |
| `full/` | full flavor（63 providers）的同类产物 |

## native

`native`：core、base、txt、pdf、office、ebook、cli，约 14 个 T1 provider。
完全从源码构建，不依赖旧树。

## full

`full`：16 个吸收后的源码包，55 个 provider，111 个 format id。
不需要 `vendor/v03` 或 `legacy/v0.3`；`build_release.py --flavor full` 直接
从源码工作区构建。

## 验证

```powershell
python tools/verify_release.py --artifacts dist/0.5.0/win-x64/full
# verification passed
```

验证范围：CLI、C SDK（含 consumer 编译运行）、Python wheel、Zig 包。
