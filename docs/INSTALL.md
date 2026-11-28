# 安装

安装产物按语言划分。所有路径都是解压后的相对路径。

## CLI

```powershell
Expand-Archive quirewise-0.5.0-win-x64.zip -DestinationPath quirewise
.\quirewise\quirewise.exe --version
.\quirewise\quirewise.exe --providers
```

`providers.json` 是同一版本的只读能力快照，便于离线核对。

## C SDK

```cmake
find_package(QuirewiseCore CONFIG REQUIRED)
find_package(QuirewiseTxt CONFIG REQUIRED)
find_package(QuirewisePdf CONFIG REQUIRED)
find_package(QuirewiseOffice CONFIG REQUIRED)
find_package(QuirewiseEbook CONFIG REQUIRED)

target_link_libraries(app PRIVATE
    Quirewise::Core Quirewise::Txt Quirewise::Pdf
    Quirewise::Office Quirewise::Ebook)
```

配置时指定前缀：

```powershell
cmake -S examples\consumer -B build -DCMAKE_PREFIX_PATH=path\to\c-sdk
```

`lib/pkgconfig/quirewise.pc` 供 pkg-config 使用；`include/quirewise_capi.h`
是给 Python/Zig 薄绑定用的稳定 C ABI。

## Python wheel

```powershell
python -m venv .venv
.venv\Scripts\pip install quirewise-0.5.0-py3-none-win_amd64.whl
.venv\Scripts\python -c "import quirewise; print(quirewise.version())"
```

wheel 自带平台动态库，不需要编译器或单独安装 C SDK。

## Zig

把解压目录作为包依赖；模块名是 `quirewise`：

```zig
const quirewise = @import("quirewise");
try std.testing.expect(quirewise.version().len > 0);
```

包内已包含合并后的 `lib/quirewise_capi.a`，`zig build test` 会做一次链接冒烟。

## 校验

```powershell
# Linux/macOS
sha256sum -c SHA256SUMS

# Windows PowerShell
Get-Content SHA256SUMS | ForEach-Object {
    $hash, $file = $_ -split '\s+', 2
    if ((Get-FileHash -Algorithm SHA256 -Path $file).Hash -ne $hash.ToUpper()) {
        throw "hash mismatch: $file"
    }
}
```

也可以直接运行本仓库的 `tools/verify_release.py`，它会同时做安装与功能验证。
