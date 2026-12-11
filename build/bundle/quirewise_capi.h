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
#  if defined(__GNUC__)
#    define QWC_API __attribute__((visibility("default")))
#  else
#    define QWC_API
#  endif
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

/* ------------------------------------------------------------ PDF view --- */

/*
 * PDF view handles (quirewise-pdf-view). A handle is opaque; page_count,
 * lock_state and page_text_json never fail on a valid handle. On failure the
 * `char **out_error` string is malloc-owned and released with qwc_string_free().
 */

QWC_API QwStatus qwc_pdf_open_file(const char *path, const char *password,
                                   void **out_doc, char **out_error);
QWC_API void qwc_pdf_close(void *doc);
QWC_API size_t qwc_pdf_page_count(void *doc);

/* lock_state: 0 unlocked, 1 locked, 2 wrong password, -1 invalid handle. */
QWC_API int qwc_pdf_lock_state(void *doc);

/* Unlocks in place; the handle stays usable when the password is rejected. */
QWC_API QwStatus qwc_pdf_unlock(void *doc, const char *password,
                                char **out_error);

/*
 * Writes media/crop boxes (x0,y0,x1,y1), flags and rotated size through the
 * optional out pointers.
 */
QWC_API QwStatus qwc_pdf_page_info(void *doc, size_t index, double *out_media,
                                   double *out_crop, int *out_has_crop,
                                   int *out_rotation, double *out_width,
                                   double *out_height, double *out_user_unit,
                                   char **out_error);

/* Page text runs as JSON (text is JSON-escaped, no base64 anywhere). */
QWC_API QwStatus qwc_pdf_page_text_json(void *doc, size_t index,
                                        char **out_json, char **out_error);

/* Raster options. `qwc_pdf_raster_options_init` fills the defaults
 * (scale 1, page CropBox, opaque white background, 4096x4096 budget). */
typedef struct qwc_pdf_raster_options {
    size_t struct_size;
    double scale;
    int has_viewport;
    double viewport_x0;
    double viewport_y0;
    double viewport_x1;
    double viewport_y1;
    int allow_truncated;
    unsigned long long max_pixels;
    unsigned int background; /* 0xAABBGGRR */
} qwc_pdf_raster_options;

QWC_API void qwc_pdf_raster_options_init(qwc_pdf_raster_options *options);

/* Rasterizes a page into RGBA8 (top-down, 4 bytes per pixel). The pixel buffer
 * is malloc-owned: release it with qwc_pdf_raster_free(). `truncated` reports
 * that the pixel budget clipped the extent (allow_truncated). */
QWC_API QwStatus qwc_pdf_raster(void *doc, size_t index,
                                const qwc_pdf_raster_options *options,
                                unsigned char **out_pixels, int *out_width,
                                int *out_height, size_t *out_bytes,
                                size_t *out_ops_skipped, int *out_truncated,
                                char **out_error);
QWC_API void qwc_pdf_raster_free(unsigned char *pixels);

/* Thumbnail: fits the page in max_width x max_height device pixels without
 * upscaling beyond options->scale. Output contract matches qwc_pdf_raster. */
QWC_API QwStatus qwc_pdf_thumbnail(void *doc, size_t index,
                                   unsigned int max_width,
                                   unsigned int max_height,
                                   const qwc_pdf_raster_options *options,
                                   unsigned char **out_pixels, int *out_width,
                                   int *out_height, size_t *out_bytes,
                                   size_t *out_ops_skipped, int *out_truncated,
                                   char **out_error);

/* R12: recommended application action for a status (see QwStatusAction). */
QWC_API int qwc_status_action(int status);
/* Stable token for an action, e.g. "reduce_resource". Static storage. */
QWC_API const char *qwc_status_action_name(int action);

/* Frees a string returned through any `char **` out-parameter. */
QWC_API void qwc_string_free(char *text);

#ifdef __cplusplus
}
#endif

#endif /* QUIREWISE_CAPI_H */
