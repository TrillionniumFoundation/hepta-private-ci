#include "sqlite_owned_v7_internal.h"

int hso7_create(const unsigned char *filename, size_t bytes, const uint64_t owner[2],
                const uint64_t database[2], hso7_session **output) {
    if (output == NULL) return HSO7_INVALID;
    *output = NULL;
    if (filename == NULL || bytes == 0 || bytes == SIZE_MAX || filename[0] != '/' ||
        memchr(filename, 0, bytes) != NULL || owner == NULL || database == NULL ||
        (owner[0] | owner[1]) == 0 || (database[0] | database[1]) == 0) return HSO7_INVALID;
    hso7_session *s = calloc(1, sizeof(*s));
    if (s == NULL) return HSO7_ALLOCATION;
    s->filename = malloc(bytes + 1);
    if (s->filename == NULL) { free(s); return HSO7_ALLOCATION; }
    memcpy(s->filename, filename, bytes); s->filename[bytes] = 0;
    memcpy(s->expected.owner, owner, 16); memcpy(s->expected.database, database, 16);
    s->expected.revision = 1;
    s->thread = pthread_self();
    *output = s;
    return HSO7_OK;
}

int hso7_expected_now(const hso7_session *s, hso7_expected *expected) {
    if (!hso7_on_thread(s)) return HSO7_WRONG_THREAD;
    if (expected == NULL) return HSO7_INVALID;
    *expected = s->expected;
    return HSO7_OK;
}

int hso7_destroy(hso7_session *s) {
    if (!hso7_on_thread(s)) return HSO7_WRONG_THREAD;
    if (s->database_handle != NULL || s->statement != NULL || s->file_scoped || s->quarantine ||
        (s->initialized && (s->policy[2] != 6 || s->policy[11] == 5 ||
                            s->policy[18] != 1))) return HSO7_RETAINED;
    if (s->files != NULL) {
        if (hso7_files_release_attached(s->files) != SQLITE_OK) {
            hso7_quarantine(s);
            return HSO7_RETAINED;
        }
        s->files = NULL;
    }
    hso7_cancel_release(s->cancel);
    free(s->filename); free(s);
    return HSO7_OK;
}
