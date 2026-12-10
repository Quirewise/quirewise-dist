#include "quirewise_capi.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "quirewise/core/core.h"
#include "quirewise/ebook/ebook.h"
#include "quirewise/office/office.h"
#include "quirewise/pdf/pdf.h"
#include "quirewise/pdf_raster/pdf_raster.h"
#include "quirewise/pdf_view/pdf_view.h"
#include "quirewise/txt/txt.h"

#ifdef QWC_FULL
#  include "quirewise/archive/archive.h"
#  include "quirewise/audio/audio.h"
#  include "quirewise/comic/comic.h"
#  include "quirewise/data/data.h"
#  include "quirewise/ebook_extras/ebook_extras.h"
#  include "quirewise/image/image.h"
#  include "quirewise/office_extras/office_extras.h"
#  include "quirewise/page/page.h"
#  ifndef QWC_NO_PDG
#    include "quirewise/pdg/provider.h"
#  endif
#  include "quirewise/spreadsheet/spreadsheet.h"
#  include "quirewise/subtitle/subtitle.h"
#  include "quirewise/text/text.h"
#  include "quirewise/vector/vector.h"
#  include "quirewise/xps/xps.h"
#endif

#ifndef QUIREWISE_PRODUCT_VERSION
#  define QUIREWISE_PRODUCT_VERSION "0.5.0"
#endif

#define QWC_API_VERSION 3

static char *qwc_strdup(const char *text) {
    size_t length;
    char *copy;
    if (text == NULL) {
        return NULL;
    }
    length = strlen(text);
    copy = (char *)malloc(length + 1u);
    if (copy != NULL) {
        memcpy(copy, text, length + 1u);
    }
    return copy;
}

static char *qwc_error_string(QwStatus status, const QwReport *report) {
    const QwError *error = report != NULL ? qw_report_error(report) : NULL;
    const char *code =
        error != NULL && error->code[0] != '\0' ? error->code
                                                 : qw_status_name(status);
    const char *message =
        error != NULL && error->message[0] != '\0' ? error->message
                                                    : "operation failed";
    char buffer[768];
    snprintf(buffer, sizeof(buffer), "%s: %s", code, message);
    return qwc_strdup(buffer);
}

static int qwc_parse_repair(const char *text, int *out_level) {
    if (out_level == NULL) {
        return 0;
    }
    *out_level = QW_REPAIR_NONE;
    if (text == NULL || text[0] == '\0') {
        return 1;
    }
    if (strcmp(text, "R1") == 0 || strcmp(text, "r1") == 0) {
        *out_level = QW_REPAIR_R1;
        return 1;
    }
    if (strcmp(text, "R2") == 0 || strcmp(text, "r2") == 0) {
        *out_level = QW_REPAIR_R2;
        return 1;
    }
    if (strcmp(text, "R3") == 0 || strcmp(text, "r3") == 0) {
        *out_level = QW_REPAIR_R3;
        return 1;
    }
    return 0;
}

static int qwc_register(void) {
    static int state = 0; /* 0 = not attempted, 1 = ok, -1 = failed */
    QwError error;

    if (state != 0) {
        return state > 0 ? 0 : state;
    }
    qw_error_clear(&error);
    if (quirewise_txt_register_all(&error) != QW_STATUS_OK ||
        quirewise_pdf_register(&error) != QW_STATUS_OK ||
        quirewise_office_register_all(&error) != QW_STATUS_OK ||
        quirewise_ebook_register_all(&error) != QW_STATUS_OK) {
        state = -1;
        return state;
    }
#ifdef QWC_FULL
    if (quirewise_image_register(&error) != QW_STATUS_OK ||
        quirewise_subtitle_register(&error) != QW_STATUS_OK ||
        quirewise_data_register(&error) != QW_STATUS_OK ||
        quirewise_text_register(&error) != QW_STATUS_OK ||
        quirewise_comic_register(&error) != QW_STATUS_OK ||
        quirewise_archive_register(&error) != QW_STATUS_OK ||
        quirewise_page_register(&error) != QW_STATUS_OK ||
#ifndef QWC_NO_PDG
        quirewise_pdg_register(&error) != QW_STATUS_OK ||
#endif
        quirewise_vector_register(&error) != QW_STATUS_OK ||
        quirewise_audio_register(&error) != QW_STATUS_OK ||
        quirewise_spreadsheet_register(&error) != QW_STATUS_OK ||
        quirewise_ebook_extras_register(&error) != QW_STATUS_OK ||
        quirewise_office_extras_register(&error) != QW_STATUS_OK ||
        quirewise_xps_register(&error) != QW_STATUS_OK) {
        state = -1;
        return state;
    }
#endif
    state = 1;
    return 0;
}

/* Uses the registered extensions when the caller did not pass a format hint. */
static const char *qwc_hint_for_path(const char *path, const char *format_hint,
                                     char *buffer, size_t buffer_size) {
    if (format_hint != NULL && format_hint[0] != '\0') {
        return format_hint;
    }
    if (path != NULL &&
        qw_registry_format_from_extension(path, buffer, buffer_size) ==
            QW_STATUS_OK) {
        return buffer;
    }
    return NULL;
}

const char *qwc_version(void) {
    return QUIREWISE_PRODUCT_VERSION;
}

int qwc_api_version(void) {
    return QWC_API_VERSION;
}

QwStatus qwc_register_all(void) {
    return qwc_register();
}

QwStatus qwc_read_file(const char *path, const char *format_hint,
                  const char *repair, int mode, long first_page,
                  long last_page, int has_pages, char **out,
                  char **out_error) {
    QwReadOptions options;
    QwError error;
    QwSource source;
    QwReport *report;
    QwDocument *document = NULL;
    QwBuffer buffer;
    QwSink sink;
    char hint_buffer[32];
    const char *hint;
    int repair_level;
    int status;

    if (out != NULL) {
        *out = NULL;
    }
    if (out_error != NULL) {
        *out_error = NULL;
    }
    if (path == NULL || out == NULL) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/invalid_argument: path is null");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    if (qwc_register() != 0) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/register: cannot register providers");
        }
        return QW_STATUS_ERR_INTERNAL;
    }
    if (!qwc_parse_repair(repair, &repair_level)) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/repair: unknown repair level");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    if (has_pages && (first_page < 0 || last_page < first_page)) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/pages: invalid page range");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    qw_error_clear(&error);
    memset(&source, 0, sizeof(source));
    status = qw_source_file(path, &source, &error);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/io: cannot open the input");
        }
        return status;
    }
    hint = qwc_hint_for_path(path, format_hint, hint_buffer, sizeof(hint_buffer));
    qw_read_options_init(&options);
    options.format_hint = hint;
    options.repair_level = repair_level;
    options.metadata_only = 0;
    if (has_pages) {
        options.page_first = (size_t)first_page;
        options.page_last = (size_t)last_page;
        options.has_page_range = 1;
    }
    report = qw_report_create();
    if (report == NULL) {
        qw_source_close(&source);
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/out_of_memory: cannot create a report");
        }
        return QW_STATUS_ERR_OUT_OF_MEMORY;
    }
    status = qw_read(&source, &options, &document, report);
    qw_source_close(&source);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_error_string((QwStatus)status, report);
        }
        qw_report_destroy(report);
        return status;
    }
    qw_buffer_init(&buffer);
    if (mode == QWC_READ_TEXT) {
        memset(&sink, 0, sizeof(sink));
        status = qw_sink_memory(&buffer, &sink);
        if (status == QW_STATUS_OK) {
            status = qw_write(document, "txt", NULL, &sink, report);
        }
        (void)qw_sink_close(&sink);
    } else {
        status = qw_document_serialize(document, QW_IR_FORMAT_JSON, &buffer);
    }
    qw_document_free(document);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_error_string((QwStatus)status, report);
        }
        qw_buffer_free(&buffer);
        qw_report_destroy(report);
        return status;
    }
    *out = (char *)malloc(buffer.size + 1u);
    if (*out == NULL) {
        qw_buffer_free(&buffer);
        qw_report_destroy(report);
        return QW_STATUS_ERR_OUT_OF_MEMORY;
    }
    if (buffer.size > 0u) {
        memcpy(*out, buffer.data, buffer.size);
    }
    (*out)[buffer.size] = '\0';
    qw_buffer_free(&buffer);
    qw_report_destroy(report);
    return QW_STATUS_OK;
}

QwStatus qwc_convert_file(const char *in_path, const char *format_hint,
                     const char *target, const char *out_path,
                     const char *profile, int overwrite, char **out_error) {
    QwReadOptions read_options;
    QwWriteOptions write_options;
    QwError error;
    QwSource source;
    QwSink sink;
    QwReport *report;
    QwDocument *document = NULL;
    char hint_buffer[32];
    const char *hint;
    int status;

    if (out_error != NULL) {
        *out_error = NULL;
    }
    if (in_path == NULL || target == NULL || out_path == NULL) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("convert/invalid_argument: missing path or target");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    if (qwc_register() != 0) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("convert/register: cannot register providers");
        }
        return QW_STATUS_ERR_INTERNAL;
    }
    qw_error_clear(&error);
    memset(&source, 0, sizeof(source));
    status = qw_source_file(in_path, &source, &error);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("convert/io: cannot open the input");
        }
        return status;
    }
    qw_read_options_init(&read_options);
    read_options.format_hint = qwc_hint_for_path(
        in_path, format_hint, hint_buffer, sizeof(hint_buffer));
    report = qw_report_create();
    if (report == NULL) {
        qw_source_close(&source);
        return QW_STATUS_ERR_OUT_OF_MEMORY;
    }
    status = qw_read(&source, &read_options, &document, report);
    qw_source_close(&source);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_error_string((QwStatus)status, report);
        }
        qw_report_destroy(report);
        return status;
    }
    memset(&sink, 0, sizeof(sink));
    status = qw_sink_file(out_path, overwrite, &sink, &error);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("convert/io: cannot open the output");
        }
        qw_document_free(document);
        qw_report_destroy(report);
        return status;
    }
    qw_write_options_init(&write_options);
    write_options.overwrite = overwrite;
    write_options.profile = profile;
    status = qw_write(document, target, &write_options, &sink, report);
    if (qw_sink_close(&sink) != QW_STATUS_OK && status == QW_STATUS_OK) {
        status = QW_STATUS_ERR_IO;
    }
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_error_string((QwStatus)status, report);
        }
    }
    qw_document_free(document);
    qw_report_destroy(report);
    return status;
}

QwStatus qwc_providers_json(char **out_json, char **out_error) {
    QwBuffer buffer;
    QwError error;
    int status;

    if (out_json != NULL) {
        *out_json = NULL;
    }
    if (out_error != NULL) {
        *out_error = NULL;
    }
    if (out_json == NULL) {
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    if (qwc_register() != 0) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("providers/register: cannot register providers");
        }
        return QW_STATUS_ERR_INTERNAL;
    }
    qw_error_clear(&error);
    qw_buffer_init(&buffer);
    status = qw_registry_describe_json(&buffer, &error);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            *out_error = qwc_error_string((QwStatus)status, NULL);
        }
        qw_buffer_free(&buffer);
        return status;
    }
    *out_json = (char *)malloc(buffer.size + 1u);
    if (*out_json == NULL) {
        qw_buffer_free(&buffer);
        return QW_STATUS_ERR_OUT_OF_MEMORY;
    }
    if (buffer.size > 0u) {
        memcpy(*out_json, buffer.data, buffer.size);
    }
    (*out_json)[buffer.size] = '\0';
    qw_buffer_free(&buffer);
    return QW_STATUS_OK;
}


static char *qwc_pdf_error_string(QwStatus status, void *doc) {
    const QwError *error =
        qw_pdf_view_last_error((const QwPdfViewDoc *)doc);
    const char *code =
        error != NULL && error->code[0] != '\0' ? error->code
                                                : qw_status_name(status);
    const char *message = error != NULL && error->message[0] != '\0'
                              ? error->message
                              : "pdf view operation failed";
    char buffer[768];
    snprintf(buffer, sizeof(buffer), "%s: %s (%s)", code, message,
             qw_status_name(status));
    return qwc_strdup(buffer);
}

static void qwc_pdf_json_string(QwBuffer *buffer, const char *text) {
    const unsigned char *cursor = (const unsigned char *)text;
    if (text == NULL) {
        qw_buffer_append(buffer, "null", 4u);
        return;
    }
    qw_buffer_append_byte(buffer, (uint8_t)'"');
    while (*cursor != 0u) {
        unsigned char c = *cursor++;
        if (c == '"' || c == '\\') {
            qw_buffer_append_byte(buffer, (uint8_t)'\\');
            qw_buffer_append_byte(buffer, c);
        } else if (c == '\n') {
            qw_buffer_append(buffer, "\\n", 2u);
        } else if (c == '\r') {
            qw_buffer_append(buffer, "\\r", 2u);
        } else if (c == '\t') {
            qw_buffer_append(buffer, "\\t", 2u);
        } else if (c < 0x20u) {
            char escaped[7];
            snprintf(escaped, sizeof(escaped), "\\u%04x", c);
            qw_buffer_append(buffer, escaped, 6u);
        } else {
            qw_buffer_append_byte(buffer, c);
        }
    }
    qw_buffer_append_byte(buffer, (uint8_t)'"');
}

QwStatus qwc_pdf_open_file(const char *path, const char *password,
                           void **out_doc, char **out_error) {
    QwPdfViewOptions options;
    QwPdfViewDoc *doc = NULL;
    QwError error;
    QwStatus status;

    if (out_doc == NULL) {
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    *out_doc = NULL;
    if (out_error != NULL) *out_error = NULL;
    qw_pdf_view_options_init(&options);
    options.password = password;
    status = qw_pdf_view_open_file(path, &options, &doc, &error);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) *out_error = qwc_pdf_error_string(status, doc);
        qw_pdf_view_close(doc);
        return status;
    }
    *out_doc = doc;
    return QW_STATUS_OK;
}

void qwc_pdf_close(void *doc) {
    qw_pdf_view_close((QwPdfViewDoc *)doc);
}

size_t qwc_pdf_page_count(void *doc) {
    return qw_pdf_view_page_count((const QwPdfViewDoc *)doc);
}

int qwc_pdf_lock_state(void *doc) {
    if (doc == NULL) return -1;
    return (int)qw_pdf_view_lock_state((const QwPdfViewDoc *)doc);
}

QwStatus qwc_pdf_unlock(void *doc, const char *password, char **out_error) {
    QwError error;
    QwStatus status;
    if (doc == NULL) return QW_STATUS_ERR_INVALID_ARGUMENT;
    if (out_error != NULL) *out_error = NULL;
    status = qw_pdf_view_unlock((QwPdfViewDoc *)doc, password, &error);
    if (status != QW_STATUS_OK && out_error != NULL) {
        *out_error = qwc_pdf_error_string(status, doc);
    }
    return status;
}

QwStatus qwc_pdf_page_info(void *doc, size_t index, double *out_media,
                           double *out_crop, int *out_has_crop,
                           int *out_rotation, double *out_width,
                           double *out_height, double *out_user_unit,
                           char **out_error) {
    QwPdfViewPageInfo info;
    QwStatus status;

    if (out_error != NULL) *out_error = NULL;
    status = qw_pdf_view_page_info((const QwPdfViewDoc *)doc, index, &info);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) *out_error = qwc_pdf_error_string(status, doc);
        return status;
    }
    if (out_media != NULL) {
        out_media[0] = info.media_box.x0;
        out_media[1] = info.media_box.y0;
        out_media[2] = info.media_box.x1;
        out_media[3] = info.media_box.y1;
    }
    if (out_crop != NULL) {
        out_crop[0] = info.crop_box.x0;
        out_crop[1] = info.crop_box.y0;
        out_crop[2] = info.crop_box.x1;
        out_crop[3] = info.crop_box.y1;
    }
    if (out_has_crop != NULL) *out_has_crop = info.has_crop_box;
    if (out_rotation != NULL) *out_rotation = info.rotation;
    if (out_width != NULL) *out_width = info.width;
    if (out_height != NULL) *out_height = info.height;
    if (out_user_unit != NULL) *out_user_unit = info.user_unit;
    return QW_STATUS_OK;
}

QwStatus qwc_pdf_page_text_json(void *doc, size_t index, char **out_json,
                                char **out_error) {
    QwPdfViewPageText text;
    QwBuffer buffer;
    QwStatus status;
    size_t i;

    if (out_json == NULL) return QW_STATUS_ERR_INVALID_ARGUMENT;
    *out_json = NULL;
    if (out_error != NULL) *out_error = NULL;
    memset(&text, 0, sizeof(text));
    status = qw_pdf_view_page_text((QwPdfViewDoc *)doc, index, &text);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) *out_error = qwc_pdf_error_string(status, doc);
        return status;
    }
    qw_buffer_init(&buffer);
    qw_buffer_append_byte(&buffer, (uint8_t)'[');
    for (i = 0u; i < text.run_count; ++i) {
        const QwPdfViewRun *run = &text.runs[i];
        char numbers[256];
        if (i > 0u) qw_buffer_append_byte(&buffer, (uint8_t)',');
        snprintf(numbers, sizeof(numbers),
                 "{\"bbox\":[%.6g,%.6g,%.6g,%.6g],\"size\":%.6g,"
                 "\"color\":%u,\"line\":%lu,\"is_image\":%d,",
                 run->bbox.x0, run->bbox.y0, run->bbox.x1, run->bbox.y1,
                 run->font_size, (unsigned)run->color,
                 (unsigned long)run->line_id, run->is_image);
        qw_buffer_append(&buffer, numbers, strlen(numbers));
        qw_buffer_append(&buffer, "\"text\":", 7u);
        qwc_pdf_json_string(&buffer, run->text);
        qw_buffer_append(&buffer, ",\"font\":", 8u);
        qwc_pdf_json_string(&buffer, run->font_name);
        if (run->is_image) {
            char image_numbers[160];
            snprintf(image_numbers, sizeof(image_numbers), ",\"image\":{\"media\":");
            qw_buffer_append(&buffer, image_numbers, strlen(image_numbers));
            qwc_pdf_json_string(&buffer, run->image_media_type);
            snprintf(image_numbers, sizeof(image_numbers),
                     ",\"width\":%u,\"height\":%u}",
                     run->image_width, run->image_height);
            qw_buffer_append(&buffer, image_numbers, strlen(image_numbers));
        }
        qw_buffer_append_byte(&buffer, (uint8_t)'}');
    }
    qw_buffer_append_byte(&buffer, (uint8_t)']');
    qw_buffer_terminate(&buffer);
    *out_json = qwc_strdup((const char *)buffer.data);
    qw_buffer_free(&buffer);
    qw_pdf_view_page_text_free(&text);
    if (*out_json == NULL) return QW_STATUS_ERR_OUT_OF_MEMORY;
    return QW_STATUS_OK;
}

void qwc_string_free(char *text) {
    free(text);
}

void qwc_pdf_raster_options_init(qwc_pdf_raster_options *options) {
    if (options == NULL) return;
    memset(options, 0, sizeof(*options));
    options->struct_size = sizeof(*options);
    options->scale = 1.0;
    options->background = 0xFFFFFFFFu;
}


static void qwc_raster_options_defaults(const qwc_pdf_raster_options *options,
                                        QwPdfRasterOptions *defaults) {
    qw_pdf_raster_options_init(defaults);
    if (options == NULL) {
        return;
    }
    defaults->scale = options->scale > 0.0 ? options->scale : 1.0;
    defaults->has_viewport = options->has_viewport;
    defaults->viewport_x0 = options->viewport_x0;
    defaults->viewport_y0 = options->viewport_y0;
    defaults->viewport_x1 = options->viewport_x1;
    defaults->viewport_y1 = options->viewport_y1;
    defaults->allow_truncated = options->allow_truncated;
    if (options->max_pixels != 0u) {
        defaults->max_pixels = (size_t)options->max_pixels;
    }
    if (options->background != 0u) {
        defaults->background = options->background;
    }
}

QwStatus qwc_pdf_raster(void *doc, size_t index,
                        const qwc_pdf_raster_options *options,
                        unsigned char **out_pixels, int *out_width,
                        int *out_height, size_t *out_bytes,
                        size_t *out_ops_skipped, int *out_truncated,
                        char **out_error) {
    QwPdfRasterOptions defaults;
    QwPdfRasterImage image;
    QwStatus status;

    if (out_pixels == NULL || out_width == NULL || out_height == NULL ||
        out_bytes == NULL) {
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    *out_pixels = NULL;
    *out_width = 0;
    *out_height = 0;
    *out_bytes = 0u;
    if (out_ops_skipped != NULL) {
        *out_ops_skipped = 0u;
    }
    if (out_truncated != NULL) {
        *out_truncated = 0;
    }
    if (out_error != NULL) {
        *out_error = NULL;
    }
    if (doc == NULL) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/invalid_argument: document is null");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    qwc_raster_options_defaults(options, &defaults);
    memset(&image, 0, sizeof(image));
    status = qw_pdf_raster_page((const QwPdfViewDoc *)doc, index, &defaults,
                                &image);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            char buffer[256];
            snprintf(buffer, sizeof(buffer), "%s: raster failed",
                     qw_status_name(status));
            *out_error = qwc_strdup(buffer);
        }
        return status;
    }
    *out_pixels = image.pixels;
    *out_width = image.width;
    *out_height = image.height;
    *out_bytes = image.bytes;
    if (out_ops_skipped != NULL) {
        *out_ops_skipped = image.ops_skipped;
    }
    if (out_truncated != NULL) {
        *out_truncated = image.truncated;
    }
    image.pixels = NULL;
    qw_pdf_raster_image_free(&image);
    return QW_STATUS_OK;
}


QwStatus qwc_pdf_thumbnail(void *doc, size_t index, unsigned int max_width,
                           unsigned int max_height,
                           const qwc_pdf_raster_options *options,
                           unsigned char **out_pixels, int *out_width,
                           int *out_height, size_t *out_bytes,
                           size_t *out_ops_skipped, int *out_truncated,
                           char **out_error) {
    QwPdfRasterOptions defaults;
    QwPdfRasterImage image;
    QwStatus status;

    if (out_pixels == NULL || out_width == NULL || out_height == NULL ||
        out_bytes == NULL) {
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    *out_pixels = NULL;
    *out_width = 0;
    *out_height = 0;
    *out_bytes = 0u;
    if (out_ops_skipped != NULL) {
        *out_ops_skipped = 0u;
    }
    if (out_truncated != NULL) {
        *out_truncated = 0;
    }
    if (out_error != NULL) {
        *out_error = NULL;
    }
    if (doc == NULL) {
        if (out_error != NULL) {
            *out_error = qwc_strdup("read/invalid_argument: document is null");
        }
        return QW_STATUS_ERR_INVALID_ARGUMENT;
    }
    qwc_raster_options_defaults(options, &defaults);
    memset(&image, 0, sizeof(image));
    status = qw_pdf_raster_thumbnail((const QwPdfViewDoc *)doc, index,
                                     max_width, max_height, &defaults,
                                     &image);
    if (status != QW_STATUS_OK) {
        if (out_error != NULL) {
            char buffer[256];
            snprintf(buffer, sizeof(buffer), "%s: thumbnail failed",
                     qw_status_name(status));
            *out_error = qwc_strdup(buffer);
        }
        return status;
    }
    *out_pixels = image.pixels;
    *out_width = image.width;
    *out_height = image.height;
    *out_bytes = image.bytes;
    if (out_ops_skipped != NULL) {
        *out_ops_skipped = image.ops_skipped;
    }
    if (out_truncated != NULL) {
        *out_truncated = image.truncated;
    }
    return QW_STATUS_OK;
}

int qwc_status_action(int status) {
    return (int)qw_status_action((QwStatus)status);
}

const char *qwc_status_action_name(int action) {
    return qw_status_action_name((QwStatusAction)action);
}

void qwc_pdf_raster_free(unsigned char *pixels) {
    free(pixels);
}

