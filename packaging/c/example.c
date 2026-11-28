#include "quirewise_capi.h"

#include <stdio.h>

int main(int argc, char **argv) {
    char *json = NULL;
    char *error = NULL;
    int status;

    if (argc < 2) {
        fprintf(stderr, "usage: %s FILE\n", argv[0]);
        return 2;
    }
    printf("quirewise %s (capi %d)\n", qwc_version(), qwc_api_version());
    status = qwc_read_file(argv[1], argc > 2 ? argv[2] : NULL, NULL,
                           QWC_READ_JSON, 0, 0, 0, &json, &error);
    if (status != 0) {
        fprintf(stderr, "read failed (%d): %s\n", status,
                error != NULL ? error : "unknown");
        qwc_string_free(error);
        return 1;
    }
    printf("%.160s\n", json);
    qwc_string_free(json);
    return 0;
}
