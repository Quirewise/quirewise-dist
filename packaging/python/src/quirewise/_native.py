"""ctypes binding to the bundled `quirewise_capi` shared library."""

from __future__ import annotations

import ctypes
import json
import os
import sys
from ctypes import (
    POINTER,
    byref,
    c_char_p,
    c_double,
    c_int,
    c_long,
    c_size_t,
    c_ubyte,
    c_uint,
    c_ulonglong,
    c_void_p,
    string_at,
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

_lib.qwc_pdf_open_file.restype = c_int
_lib.qwc_pdf_open_file.argtypes = [
    c_char_p,
    c_char_p,
    POINTER(c_void_p),
    POINTER(c_char_p),
]
_lib.qwc_pdf_close.restype = None
_lib.qwc_pdf_close.argtypes = [c_void_p]
_lib.qwc_pdf_page_count.restype = c_size_t
_lib.qwc_pdf_page_count.argtypes = [c_void_p]
_lib.qwc_pdf_lock_state.restype = c_int
_lib.qwc_pdf_lock_state.argtypes = [c_void_p]
_lib.qwc_pdf_unlock.restype = c_int
_lib.qwc_pdf_unlock.argtypes = [c_void_p, c_char_p, POINTER(c_char_p)]
_lib.qwc_pdf_page_info.restype = c_int
_lib.qwc_pdf_page_info.argtypes = [
    c_void_p,
    c_size_t,
    POINTER(c_double),
    POINTER(c_double),
    POINTER(c_int),
    POINTER(c_int),
    POINTER(c_double),
    POINTER(c_double),
    POINTER(c_double),
    POINTER(c_char_p),
]
_lib.qwc_pdf_page_text_json.restype = c_int
_lib.qwc_pdf_page_text_json.argtypes = [
    c_void_p,
    c_size_t,
    POINTER(c_char_p),
    POINTER(c_char_p),
]
class RasterOptions(ctypes.Structure):
    _fields_ = [
        ("struct_size", c_size_t),
        ("scale", c_double),
        ("has_viewport", c_int),
        ("viewport_x0", c_double),
        ("viewport_y0", c_double),
        ("viewport_x1", c_double),
        ("viewport_y1", c_double),
        ("allow_truncated", c_int),
        ("max_pixels", c_ulonglong),
        ("background", c_uint),
    ]


_lib.qwc_pdf_raster_options_init.restype = None
_lib.qwc_pdf_raster_options_init.argtypes = [POINTER(RasterOptions)]
_lib.qwc_pdf_raster.restype = c_int
_lib.qwc_pdf_raster.argtypes = [
    c_void_p,
    c_size_t,
    POINTER(RasterOptions),
    POINTER(POINTER(c_ubyte)),
    POINTER(c_int),
    POINTER(c_int),
    POINTER(c_size_t),
    POINTER(c_size_t),
    POINTER(c_int),
    POINTER(c_char_p),
]
_lib.qwc_pdf_raster_free.restype = None
_lib.qwc_pdf_raster_free.argtypes = [POINTER(c_ubyte)]

_lib.qwc_pdf_thumbnail.restype = c_int
_lib.qwc_pdf_thumbnail.argtypes = [
    c_void_p,
    c_size_t,
    c_uint,
    c_uint,
    POINTER(RasterOptions),
    POINTER(POINTER(c_ubyte)),
    POINTER(c_int),
    POINTER(c_int),
    POINTER(c_size_t),
    POINTER(c_size_t),
    POINTER(c_int),
    POINTER(c_char_p),
]
_lib.qwc_status_action.restype = c_int
_lib.qwc_status_action.argtypes = [c_int]
_lib.qwc_status_action_name.restype = c_char_p
_lib.qwc_status_action_name.argtypes = [c_int]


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


def status_action(status: int) -> str:
    """R12: recommended application action for a QwStatus code."""
    name = _lib.qwc_status_action_name(_lib.qwc_status_action(int(status)))
    return name.decode("utf-8") if name else ""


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

_LOCK_STATES = {0: "unlocked", 1: "locked", 2: "wrong_password"}


def open_pdf(path, password: str | None = None) -> "PdfDocument":
    """Open a PDF through quirewise-pdf-view and return a handle."""
    handle = c_void_p()
    error = c_char_p()
    status = _lib.qwc_pdf_open_file(
        _encode(os.fspath(path)), _encode(password), byref(handle), byref(error)
    )
    if status != 0:
        _raise(status, error)
    return PdfDocument(handle)


class PdfDocument:
    """A PDF handle: page geometry, text runs and the lock state machine.

    The handle is not thread safe; use one handle per thread. Use it as a
    context manager to guarantee the native handle is released.
    """

    def __init__(self, handle: c_void_p) -> None:
        self._handle = handle

    def close(self) -> None:
        if self._handle:
            _lib.qwc_pdf_close(self._handle)
            self._handle = c_void_p()

    def __enter__(self) -> "PdfDocument":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def __del__(self) -> None:  # pragma: no cover - best effort
        self.close()

    @property
    def page_count(self) -> int:
        return int(_lib.qwc_pdf_page_count(self._handle))

    @property
    def lock_state(self) -> str:
        return _LOCK_STATES.get(int(_lib.qwc_pdf_lock_state(self._handle)),
                                "invalid")

    def unlock(self, password: str) -> None:
        error = c_char_p()
        status = _lib.qwc_pdf_unlock(
            self._handle, _encode(password), byref(error)
        )
        if status != 0:
            _raise(status, error)


    def rasterize(self, index: int = 0, scale: float = 1.0,
                  viewport: tuple | None = None,
                  allow_truncated: bool = False,
                  max_pixels: int | None = None,
                  background: int | None = None) -> dict:
        """RGBA8 raster of page `index` (top-down, 4 bytes per pixel).

        `viewport` is an optional page-space (x0, y0, x1, y1) rectangle;
        `allow_truncated` clips to `max_pixels` instead of failing.
        """
        options = RasterOptions()
        _lib.qwc_pdf_raster_options_init(byref(options))
        if scale > 0.0:
            options.scale = float(scale)
        if viewport is not None:
            if len(viewport) != 4:
                raise ValueError("viewport must be (x0, y0, x1, y1)")
            options.has_viewport = 1
            options.viewport_x0, options.viewport_y0, options.viewport_x1, \
                options.viewport_y1 = (float(value) for value in viewport)
        options.allow_truncated = 1 if allow_truncated else 0
        if max_pixels is not None:
            options.max_pixels = int(max_pixels)
        if background is not None:
            options.background = int(background)
        pixels = POINTER(c_ubyte)()
        width = c_int(0)
        height = c_int(0)
        size = c_size_t(0)
        skipped = c_size_t(0)
        truncated = c_int(0)
        error = c_char_p()
        status = _lib.qwc_pdf_raster(
            self._handle,
            c_size_t(index),
            byref(options),
            byref(pixels),
            byref(width),
            byref(height),
            byref(size),
            byref(skipped),
            byref(truncated),
            byref(error),
        )
        if status != 0:
            _raise(status, error)
        data = bytes(string_at(pixels, size.value)) if pixels else b""
        if pixels:
            _lib.qwc_pdf_raster_free(pixels)
        return {
            "width": int(width.value),
            "height": int(height.value),
            "pixels": data,
            "bytes": int(size.value),
            "ops_skipped": int(skipped.value),
            "truncated": bool(truncated.value),
        }

    def thumbnail(self, max_width: int, max_height: int,
                  scale: float = 1.0, viewport: tuple | None = None,
                  max_pixels: int | None = None,
                  background: int | None = None) -> dict:
        """RGBA8 thumbnail fitted into max_width x max_height pixels.

        The page is never upscaled beyond `scale` (default 1). Output keys match
        rasterize().
        """
        if max_width <= 0 or max_height <= 0:
            raise ValueError("max_width and max_height must be positive")
        options = RasterOptions()
        _lib.qwc_pdf_raster_options_init(byref(options))
        if scale > 0.0:
            options.scale = float(scale)
        if viewport is not None:
            if len(viewport) != 4:
                raise ValueError("viewport must be (x0, y0, x1, y1)")
            options.has_viewport = 1
            options.viewport_x0, options.viewport_y0, options.viewport_x1, \
                options.viewport_y1 = (float(value) for value in viewport)
        if max_pixels is not None:
            options.max_pixels = int(max_pixels)
        if background is not None:
            options.background = int(background)
        pixels = POINTER(c_ubyte)()
        width = c_int(0)
        height = c_int(0)
        size = c_size_t(0)
        skipped = c_size_t(0)
        truncated = c_int(0)
        error = c_char_p()
        status = _lib.qwc_pdf_thumbnail(
            self._handle,
            c_size_t(0),
            c_uint(int(max_width)),
            c_uint(int(max_height)),
            byref(options),
            byref(pixels),
            byref(width),
            byref(height),
            byref(size),
            byref(skipped),
            byref(truncated),
            byref(error),
        )
        if status != 0:
            _raise(status, error)
        data = bytes(string_at(pixels, size.value)) if pixels else b""
        if pixels:
            _lib.qwc_pdf_raster_free(pixels)
        return {
            "width": int(width.value),
            "height": int(height.value),
            "pixels": data,
            "bytes": int(size.value),
            "ops_skipped": int(skipped.value),
            "truncated": bool(truncated.value),
        }

    def page_info(self, index: int) -> dict:
        media = (c_double * 4)()
        crop = (c_double * 4)()
        has_crop = c_int(0)
        rotation = c_int(0)
        width = c_double(0.0)
        height = c_double(0.0)
        user_unit = c_double(1.0)
        error = c_char_p()
        status = _lib.qwc_pdf_page_info(
            self._handle,
            c_size_t(index),
            media,
            crop,
            byref(has_crop),
            byref(rotation),
            byref(width),
            byref(height),
            byref(user_unit),
            byref(error),
        )
        if status != 0:
            _raise(status, error)
        return {
            "index": index,
            "media_box": list(media),
            "crop_box": list(crop),
            "has_crop_box": bool(has_crop.value),
            "rotation": int(rotation.value),
            "width": float(width.value),
            "height": float(height.value),
            "user_unit": float(user_unit.value),
        }

    def page_text(self, index: int) -> list:
        out = c_char_p()
        error = c_char_p()
        status = _lib.qwc_pdf_page_text_json(
            self._handle, c_size_t(index), byref(out), byref(error)
        )
        if status != 0:
            _raise(status, error)
        try:
            return json.loads(_decode(out.value))
        finally:
            _lib.qwc_string_free(out)
