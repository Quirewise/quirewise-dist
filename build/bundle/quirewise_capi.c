#include "quirewise_capi.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "quirewise/core/core.h"
#include "quirewise/ebook/ebook.h"
#include "quirewise/office/office.h"
#include "quirewise/pdf/pdf.h"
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

#define QWC_API_VERSION 1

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

void qwc_string_free(char *text) {
    free(text);
}
