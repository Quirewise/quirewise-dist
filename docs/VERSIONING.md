# 版本与接口

## 版本

- 产品版本在 `VERSION` 文件里（当前 `0.5.0`），与源工作区各包的 CMake
  `project(VERSION ...)` 同步。
- 发布目录是 `dist/<version>/<platform>/`；同一版本可以有多平台目录。
- 源工作区是多仓库结构；`manifest.json` 记录每个组件的 commit，`VERSION`
  只表达产品语义版本。

## 接口版本

| 接口 | 版本 | 稳定性 |
|---|---|---|
| IR JSON schema | `1.0` | 冻结；只允许追加字段 |
| C API shim（`quirewise_capi.h`） | `1` | 追加式；破坏性变更升版本 |
| Python 包 | 与产品版本一致 | 遵循语义化版本 |
| Zig 包 | 与产品版本一致 | 模块 `quirewise` |

## 兼容性

- C SDK 的 CMake 包兼容策略是 `SameMajorVersion`；
- Python wheel 用 `py3-none-<platform>` 标签，适用于 CPython 3.9+（ctypes）；
- Zig 包随 Zig 版本升级：当前用 Zig 0.16 构建与验证，`build.zig.zon` 的
  `minimum_zig_version` 在 Zig 包内维护。

## 弃用

破坏性变更必须：

1. 在源工作区 `docs/plan/V0.5_PLAN.md` 或后续计划里写明；
2. 提升产品次版本号与对应接口版本；
3. 在本仓库 `docs/RELEASE_PROCESS.md` 的发布记录里注明迁移方式。
