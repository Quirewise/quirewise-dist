#include <stdio.h>
#include <string.h>

#include "quirewise_capi.h"

static int failures;

static void check(int condition, const char *message) {
    if (!condition) {
        ++failures;
        fprintf(stderr, "capi_pdf_test: %s\n", message);
    }
}

static void test_geometry(const char *path) {
    void *doc = NULL;
    char *error = NULL;
    double media[4] = {0.0, 0.0, 0.0, 0.0};
    double crop[4] = {0.0, 0.0, 0.0, 0.0};
    int has_crop = 0;
    int rotation = -1;
    double width = 0.0;
    double height = 0.0;
    double user_unit = 0.0;
    char *json = NULL;

    check(qwc_pdf_open_file(path, NULL, &doc, &error) == QW_STATUS_OK,
          "open cropbox");
    check(doc != NULL, "handle present");
    if (doc == NULL) {
        if (error != NULL) qwc_string_free(error);
        return;
    }
    check(qwc_pdf_page_count(doc) == 1u, "page count");
    check(qwc_pdf_lock_state(doc) == 0, "unlocked");
    check(qwc_pdf_page_info(doc, 0u, media, crop, &has_crop, &rotation, &width,
                            &height, &user_unit, &error) == QW_STATUS_OK,
          "page info");
    check(media[0] == 0.0 && media[3] == 8.0, "media box");
    check(has_crop == 1 && crop[0] == 4.0 && crop[2] == 12.0, "crop box");
    check(rotation == 0, "rotation");
    check(width == 8.0 && height == 4.0, "rotated size");
    check(user_unit == 1.0, "user unit");
    check(qwc_pdf_page_text_json(doc, 0u, &json, &error) == QW_STATUS_OK,
          "page text json");
    check(json != NULL && json[0] == '[', "text json is an array");
    if (json != NULL) qwc_string_free(json);
    qwc_pdf_close(doc);
}

static void test_encryption(const char *path) {
    void *doc = NULL;
    char *error = NULL;
    double media[4];
    double crop[4];
    int has_crop = 0;
    int rotation = 0;
    double width = 0.0;
    double height = 0.0;
    double user_unit = 0.0;

    check(qwc_pdf_open_file(path, NULL, &doc, &error) == QW_STATUS_OK,
          "open encrypted");
    if (doc == NULL) {
        if (error != NULL) qwc_string_free(error);
        return;
    }
    check(qwc_pdf_lock_state(doc) == 1, "encrypted starts locked");
    check(qwc_pdf_page_info(doc, 0u, media, crop, &has_crop, &rotation, &width,
                            &height, &user_unit, &error) ==
              QW_STATUS_ERR_SECURITY,
          "geometry denied while locked");
    if (error != NULL) {
        qwc_string_free(error);
        error = NULL;
    }
    check(qwc_pdf_unlock(doc, "wrong", &error) == QW_STATUS_ERR_SECURITY,
          "wrong password rejected");
    check(qwc_pdf_lock_state(doc) == 2, "state is wrong password");
    if (error != NULL) {
        qwc_string_free(error);
        error = NULL;
    }
    check(qwc_pdf_unlock(doc, "secret", NULL) == QW_STATUS_OK,
          "correct password unlocks");
    check(qwc_pdf_lock_state(doc) == 0, "state is unlocked");
    check(qwc_pdf_page_info(doc, 0u, media, crop, &has_crop, &rotation, &width,
                            &height, &user_unit, NULL) == QW_STATUS_OK,
          "geometry after unlock");
    qwc_pdf_close(doc);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: capi_pdf_test <cropbox.pdf> <encrypted.pdf>\n");
        return 2;
    }
    test_geometry(argv[1]);
    test_encryption(argv[2]);
    if (failures != 0) {
        fprintf(stderr, "capi_pdf_test: %d failure(s)\n", failures);
        return 1;
    }
    puts("capi_pdf_test: all checks passed");
    return 0;
}
