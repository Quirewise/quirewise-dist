/* C SDK smoke test: register the native providers, read one text file. */

#include <stdio.h>

#include "quirewise/core/core.h"
#include "quirewise/ebook/ebook.h"
#include "quirewise/office/office.h"
#include "quirewise/pdf/pdf.h"
#include "quirewise/txt/txt.h"

int main(int argc, char **argv) {
    QwError error;
    QwReport *report;
    QwReadOptions options;
    QwSource source;
    QwDocument *document = NULL;
    const QwMetadata *metadata;
    int status;

    if (argc < 2) {
        fprintf(stderr, "usage: %s FILE\n", argv[0]);
        return 2;
    }
    qw_error_clear(&error);
    if (quirewise_txt_register_all(&error) != QW_STATUS_OK ||
        quirewise_pdf_register(&error) != QW_STATUS_OK ||
        quirewise_office_register_all(&error) != QW_STATUS_OK ||
        quirewise_ebook_register_all(&error) != QW_STATUS_OK) {
        fprintf(stderr, "cannot register the providers\n");
        return 1;
    }
    status = qw_source_file(argv[1], &source, &error);
    if (status != QW_STATUS_OK) {
        fprintf(stderr, "cannot open %s\n", argv[1]);
        return 1;
    }
    report = qw_report_create();
    qw_read_options_init(&options);
    options.format_hint = argc > 2 ? argv[2] : "txt";
    options.source_path = argv[1];
    status = qw_read(&source, &options, &document, report);
    qw_source_close(&source);
    if (status != QW_STATUS_OK || document == NULL) {
        const QwError *failure = qw_report_error(report);
        fprintf(stderr, "read failed: %s\n",
                failure != NULL ? failure->code : "unknown");
        qw_report_destroy(report);
        return 1;
    }
    metadata = qw_document_metadata(document);
    printf("quirewise consumer: format=%s size=%llu id=%.24s\n",
           qw_document_source(document)->format,
           (unsigned long long)qw_document_source(document)->size,
           qw_document_id(document));
    if (metadata != NULL && metadata->title != NULL) {
        printf("title=%s\n", metadata->title);
    }
    qw_document_free(document);
    qw_report_destroy(report);
    return 0;
}
