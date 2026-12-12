# 发布流程

> 当前状态：远端 `https://github.com/Quirewise/quirewise-dist`；`v*` tag 触发
> `release-build`（Windows native/full + 8 个 CLI 目标）与 `zig-release`
> （linux/linux-arm64/macos 交叉编译），并创建 GitHub Release。

## 1. 前置

- 源工作区干净（各嵌套仓库提交完成）；
- 工具链满足 `README.md` 的要求（CMake、Ninja、C 编译器、Python + build、
  Zig 0.16+、`ar`）；
- `VERSION` 与源工作区包版本一致。

## 2. 构建

```powershell
python tools/build_release.py --workspace ..\Quirewise
```

脚本会：配置 superbuild → 构建 → CTest → 打包 CLI/C/Python/Zig →
生成 `SHA256SUMS`、`manifest.json`、`sbom.cdx.json`。

确定性：四类产物均使用固定时间戳（CLI/C/Zig 的 zip 条目与 wheel 的
`SOURCE_DATE_EPOCH`）与排序条目；同一工具链下两次构建的 SHA-256 一致（已实测）。

## 3. 验证

```powershell
python tools/verify_release.py --artifacts dist\<version>\win-x64
```

验证是发布门槛：CLI 运行与转换、C consumer 编译、wheel 安装调用、
Zig 包测试。任一失败即阻断。

## 4. 发布 dry-run

```powershell
python tools/publish.py --artifacts dist\<version>\win-x64 --dry-run
```

它会核对 `manifest.json`、`SHA256SUMS` 和每个产物的哈希/大小，生成
`publish-plan.json`（tag、资产、步骤）。无远端时只允许 dry-run。

（远端启用后）计划步骤：

1. 打 tag `v<version>`；
2. 创建 release，上传四个产物 + `SHA256SUMS`、`manifest.json`、`sbom.cdx.json`；
3. PyPI trusted publishing（wheel）；
4. Zig 包索引：以 release 资产 URL + SHA-256 更新 `build.zig.zon` 的依赖；
5. 更新文档站与源工作区 README 的下载链接。

未启用远端时，只需要把 `dist/<version>/<platform>/` 目录归档到组织内部存储，
并在源工作区 `docs/reports/` 记录一次发布证据。

## 5. 回滚

- 产物不可变：不覆盖已发布的版本，修复走下一个补丁版本；
- 若发现严重缺陷，从 release 中标记撤回，并在 README/文档中说明；
- 源工作区用 `git revert` 恢复功能，再重新构建。

## 6. 记录

每次发布在源工作区 `docs/reports/` 写一份证据（版本、平台、产物 SHA-256、
验证结果、组件 commit）。本仓库的 `manifest.json` 是机器可读版本。
