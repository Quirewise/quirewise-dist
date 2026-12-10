"""Quirewise document conversion toolkit for Python.

The package bundles the platform native library; the public functions mirror
the CLI verbs: :func:`read` (IR v1 / text), :func:`metadata`, and
:func:`convert`.

```python
import quirewise
document = quirewise.read("input.md")
quirewise.convert("input.md", "output.pdf")
print(quirewise.providers()["providers"][0]["id"])
```
"""

from ._native import (
    PdfDocument,
    QuirewiseError,
    api_version,
    convert,
    metadata,
    open_pdf,
    providers,
    read,
    status_action,
    version,
)

__all__ = [
    "PdfDocument",
    "QuirewiseError",
    "api_version",
    "convert",
    "metadata",
    "open_pdf",
    "providers",
    "read",
    "status_action",
    "version",
]

__version__ = version()
