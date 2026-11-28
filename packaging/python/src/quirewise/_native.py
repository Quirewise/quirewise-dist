"""ctypes binding to the bundled `quirewise_capi` shared library."""

from __future__ import annotations

import ctypes
import json
import os
import sys
from ctypes import POINTER, byref, c_char_p, c_int, c_long

__all__ = [
    "QuirewiseError",
    "api_version",
    "convert",
    "metadata",
    "providers",
    "read",
    "version",
]


class QuirewiseError(Exception):
    """Raised when the C API returns a non-zero QwStatus."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"[{status}] {message}")
        self.status = status
        self.message = message


def _library_name() -> str:
    if sys.platform == "win32":
        return "quirewise_capi.dll"
    if sys.platform == "darwin":
        return "libquirewise_capi.dylib"
    return "libquirewise_capi.so"


def _candidates() -> list[str]:
    candidates: list[str] = []
    override = os.environ.get("QUIREWISE_CAPI_LIB")
    if override:
        candidates.append(override)
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "_native", _library_name()))
    return candidates


def _load() -> ctypes.CDLL:
    errors: list[str] = []
    for candidate in _candidates():
        if not os.path.exists(candidate):
            continue
        try:
            return ctypes.CDLL(candidate)
        except OSError as exc:  # pragma: no cover - platform specific
            errors.append(f"{candidate}: {exc}")
    detail = "; ".join(errors) if errors else ", ".join(_candidates())
    raise ImportError(f"cannot load the Quirewise native library ({detail})")


_lib = _load()
_lib.qwc_version.restype = c_char_p
_lib.qwc_version.argtypes = []
_lib.qwc_api_version.restype = c_int
_lib.qwc_api_version.argtypes = []
_lib.qwc_register_all.restype = c_int
_lib.qwc_register_all.argtypes = []
_lib.qwc_read_file.restype = c_int
_lib.qwc_read_file.argtypes = [
    c_char_p,
    c_char_p,
    c_char_p,
    c_int,
    c_long,
    c_long,
    c_int,
    POINTER(c_char_p),
    POINTER(c_char_p),
]
_lib.qwc_convert_file.restype = c_int
_lib.qwc_convert_file.argtypes = [
    c_char_p,
    c_char_p,
    c_char_p,
    c_char_p,
    c_char_p,
    c_int,
    POINTER(c_char_p),
]
_lib.qwc_providers_json.restype = c_int
_lib.qwc_providers_json.argtypes = [POINTER(c_char_p), POINTER(c_char_p)]
_lib.qwc_string_free.restype = None
_lib.qwc_string_free.argtypes = [c_char_p]

_TARGET_BY_EXTENSION = {
    ".txt": "txt",
    ".text": "txt",
    ".html": "html",
    ".htm": "html",
    ".md": "md",
    ".markdown": "md",
    ".pdf": "pdf",
    ".docx": "docx",
    ".epub": "epub",
    ".mobi": "mobi",
    ".azw3": "azw3",
}


def _encode(value: str | None) -> bytes | None:
    return value.encode("utf-8") if value is not None else None


def _decode(value: bytes | None) -> str:
    return value.decode("utf-8", "replace") if value else ""


def _raise(status: int, error: c_char_p) -> None:
    message = _decode(error.value) or f"status {status}"
    _lib.qwc_string_free(error)
    raise QuirewiseError(status, message)


def version() -> str:
    """Return the product version, for example ``"0.5.0"``."""
    return _decode(_lib.qwc_version())


def api_version() -> int:
    """Return the C API revision of the bundled shim."""
    return int(_lib.qwc_api_version())


def providers() -> dict:
    """Return the generated capability matrix (same shape as ``--providers``)."""
    out = c_char_p()
    error = c_char_p()
    status = _lib.qwc_providers_json(byref(out), byref(error))
    if status != 0:
        _raise(status, error)
    try:
        return json.loads(_decode(out.value))
    finally:
        _lib.qwc_string_free(out)


def _page_range(pages) -> tuple[int, int, int]:
    if pages is None:
        return 0, 0, 0
    if isinstance(pages, str):
        first_text, _, last_text = pages.partition("-")
        first = int(first_text)
        last = int(last_text) if last_text else first
    else:
        first, last = pages
        first, last = int(first), int(last)
    if first < 1 or last < first:
        raise ValueError("pages must be a 1-based range like '2-3' or (2, 3)")
    return first - 1, last - 1, 1


def read(path, format: str | None = None, repair: str | None = None,
         pages=None, text: bool = False):
    """Read ``path`` into the IR v1 dictionary (or text when ``text=True``)."""
    first, last, has_pages = _page_range(pages)
    out = c_char_p()
    error = c_char_p()
    status = _lib.qwc_read_file(
        _encode(os.fspath(path)),
        _encode(format),
        _encode(repair),
        1 if text else 0,
        first,
        last,
        has_pages,
        byref(out),
        byref(error),
    )
    if status != 0:
        _raise(status, error)
    try:
        payload = _decode(out.value)
    finally:
        _lib.qwc_string_free(out)
    return payload if text else json.loads(payload)


def metadata(path, format: str | None = None) -> dict:
    """Return a small metadata summary derived from the IR document."""
    document = read(path, format=format)
    return {
        "schema_version": document.get("schema_version"),
        "id": document.get("id"),
        "format": (document.get("source") or {}).get("format"),
        "size": (document.get("source") or {}).get("size"),
        "metadata": document.get("metadata") or {},
    }


def convert(source, destination, to: str | None = None,
            format: str | None = None, profile: str | None = None,
            overwrite: bool = True) -> None:
    """Convert ``source`` to ``destination``, inferring the target when omitted."""
    target = to
    if target is None:
        _root, extension = os.path.splitext(os.fspath(destination).lower())
        target = _TARGET_BY_EXTENSION.get(extension)
    if target is None:
        raise ValueError(
            "cannot infer the target format; pass to='pdf' (or another target)"
        )
    error = c_char_p()
    status = _lib.qwc_convert_file(
        _encode(os.fspath(source)),
        _encode(format),
        _encode(target),
        _encode(os.fspath(destination)),
        _encode(profile),
        1 if overwrite else 0,
        byref(error),
    )
    if status != 0:
        _raise(status, error)
