/* C SDK raster smoke test: open a PDF and rasterize page 0. */

#include <stdio.h>

#include "quirewise/pdf_raster/pdf_raster.h"

int main(int argc, char **argv) {
    QwPdfViewDoc *doc = NULL;
    QwPdfRasterOptions options;
    QwPdfRasterImage image;
    QwStatus status;

    if (argc < 2) {
        fprintf(stderr, "usage: %s FILE.pdf\n", argv[0]);
        return 2;
    }
    status = qw_pdf_view_open_file(argv[1], NULL, &doc, NULL);
    if (status != QW_STATUS_OK) {
        fprintf(stderr, "cannot open %s\n", argv[1]);
        return 1;
    }
    qw_pdf_raster_options_init(&options);
    options.scale = 0.5;
    status = qw_pdf_raster_page(doc, 0u, &options, &image);
    if (status != QW_STATUS_OK) {
        fprintf(stderr, "raster failed\n");
        qw_pdf_view_close(doc);
        return 1;
    }
    printf("raster=%dx%d bytes=%llu skipped=%llu truncated=%d\n", image.width,
           image.height, (unsigned long long)image.bytes,
           (unsigned long long)image.ops_skipped, image.truncated);
    qw_pdf_raster_image_free(&image);
    qw_pdf_raster_options_init(&options);
    status = qw_pdf_raster_thumbnail(doc, 0u, 64u, 64u, &options, &image);
    if (status != QW_STATUS_OK) {
        fprintf(stderr, "thumbnail failed\n");
        qw_pdf_view_close(doc);
        return 1;
    }
    printf("thumbnail=%dx%d bytes=%llu\n", image.width, image.height,
           (unsigned long long)image.bytes);
    qw_pdf_raster_image_free(&image);
    qw_pdf_view_close(doc);
    return 0;
}
