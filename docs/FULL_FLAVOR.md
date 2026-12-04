# Full flavor（63 providers）

> 状态：**完成**。full flavor 由 16 个吸收后的源码包构建；`legacy/v0.3`、
> `vendor/v03`、桥接包与 objcopy 步骤已全部移除。

## 包清单（15）

```text
core, base, txt, pdf, office, ebook, image, page, pdg,
archive, data, vector, media, xps, cli, conformance
```

| 层 | 包 | 提供的 provider |
|---|---|---|
| 内核 | `core` | IR/契约/registry |
| 基础 | `base` | 状态/压缩/加密/字符集（无 provider） |
| Native | `txt`、`pdf`、`office`、`ebook` | TXT/HTML/MD、PDF、DOCX/ODT/PPTX/ODP/XLSX/ODS/XLS/CSV/TSV/EML/HWPX、EPUB/FB2/MOBI/AZW3/MDX/MDD/HTMLZ/TXTZ/PMLZ |
| 扩展 | `image`、`page`、`archive`、`data`、`vector`、`media`、`xps` | 图像、DjVu/UVZ/CAJ/CEB、归档、数据、矢量、音频/字幕、XPS |
| 私有 | `pdg` | PDG/PDZ（单独 provider，仅依赖 page） |

## 构建

```powershell
python tools/build_release.py --flavor full --build-dir .dist-build-full
```

- 63 providers、157 format ids；
- C API shim 注册全部 provider；
- 输出：`dist/<version>/<platform>/full/` 的 CLI / C SDK / Python wheel / Zig。

## 验证基线（2026-11-28）

| 项 | 结果 |
|---|---|
| full CLI providers | 55 |
| format ids | 111 |
| conformance | 109/109 cases、5,047 checks |
| `verify_release.py` full | CLI/C/Python/Zig 全绿 |
| 源码树 | 无 `legacy/`、无 `vendor/`、无桥接/objcopy |

## 备注

`build_full_dev.py` 仍可用于开发期 63-provider CLI；它同样只依赖 16 个源码包。
