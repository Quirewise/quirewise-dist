# quirewise (Python)

Python bindings for the Quirewise document conversion toolkit. The wheel bundles
the platform `quirewise_capi` shared library, so no compiler or external runtime
is required.

```python
import quirewise

print(quirewise.version())
doc = quirewise.read("input.md")
quirewise.convert("input.docx", "output.pdf")

for provider in quirewise.providers()["providers"]:
    print(provider["id"], provider["formats"])
```

`read()` returns the canonical IR v1 dictionary (pass `text=True` for the plain
text projection). `convert()` accepts an explicit `to=` target or infers it from
the output extension.

Errors raise `quirewise.QuirewiseError` with the numeric status and the
`code: message` string produced by the C API.

The package is currently distributed for the platforms listed in the release
manifest; a source build requires the Quirewise C SDK.
