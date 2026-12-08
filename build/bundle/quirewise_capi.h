#ifndef QUIREWISE_CAPI_H
#define QUIREWISE_CAPI_H

/*
 * Minimal C ABI used by the Python and Zig convenience packages.
 *
 * The full Quirewise API remains the package-level C API (Quirewise::Core and
 * the provider packages). This shim only exposes the operations a thin foreign
 * binding needs: version, provider matrix, read-to-JSON/text, and file
 * conversion. Strings returned through `char **` are owned by the caller and
 * released with qwc_string_free().
 */

#include <stddef.h>

#include "quirewise/types/status.h"

#if defined(_WIN32)
#  if defined(QWC_BUILD_DLL)
#    define QWC_API __declspec(dllexport)
#  elif defined(QWC_STATIC)
#    define QWC_API
#  else
#    define QWC_API __declspec(dllimport)
#  endif
#else
#  define QWC_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define QWC_READ_JSON 0
#define QWC_READ_TEXT 1

/* Product version, e.g. "0.5.0". Static storage. */
QWC_API const char *qwc_version(void);
/* C API revision; bumped when the shim's signatures change. */
QWC_API int qwc_api_version(void);

/*
 * Registers every native provider once. Returns QW_STATUS_OK on success, a QwStatus code
 * on failure. Safe to call repeatedly (not thread-safe during first call).
 */
QWC_API QwStatus qwc_register_all(void);

/*
 * Reads `path` and returns either the canonical IR JSON (QW_READ_JSON) or the
 * plain-text projection (QW_READ_TEXT) in *out. `format_hint`, `repair` and the
 * page range are optional (NULL / 0 / has_pages=0). Returns 0 on success.
 * On failure *out_error receives a human-readable string (may be NULL).
 */
QWC_API QwStatus qwc_read_file(const char *path, const char *format_hint,
                          const char *repair, int mode, long first_page,
                          long last_page, int has_pages, char **out,
                          char **out_error);

/*
 * Converts `in_path` to `target` and writes `out_path` (atomic). `profile` is
 * optional (e.g. "pdf/a-2b"). Returns 0 on success.
 */
QWC_API QwStatus qwc_convert_file(const char *in_path, const char *format_hint,
                             const char *target, const char *out_path,
                             const char *profile, int overwrite,
                             char **out_error);

/* Capability matrix JSON (same bytes as `quirewise --providers`). */
QWC_API QwStatus qwc_providers_json(char **out_json, char **out_error);

/* Frees a string returned through any `char **` out-parameter. */
QWC_API void qwc_string_free(char *text);

#ifdef __cplusplus
}
#endif

#endif /* QUIREWISE_CAPI_H */
