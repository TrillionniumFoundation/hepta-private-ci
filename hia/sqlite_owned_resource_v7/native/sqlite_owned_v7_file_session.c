#include "sqlite_owned_v7_internal.h"

int hso7_create_bound_guarded(const unsigned char *filename, size_t bytes,
                             const uint64_t owner[2], const uint64_t database[2],
                             hso7_files *files, void *context,
                             hso7_commit_allowed_fn allowed, hso7_commit_fence_fn fence,
                             hso7_session **output) {
    if (output == NULL) return HSO7_INVALID;
    *output = NULL;
    if (files == NULL) return HSO7_INVALID;
    hso7_session *s = NULL;
    int status = hso7_create_guarded(filename, bytes, owner, database, context,
                                    allowed, fence, &s);
    if (status != HSO7_OK) return status;
    if (hso7_files_attach(files, s->filename) != SQLITE_OK) {
        /* create_guarded has allocated only these two objects: no callback,
         * SQLite call, cancellation reference or file ownership was accepted. */
        free(s->filename); free(s);
        return HSO7_IDENTITY;
    }
    s->files = files;
    *output = s;
    return HSO7_OK;
}

void hso7_files_effect_init(hso7_session *s, hso7_effect *effect) {
    effect->files.bound = s->files != NULL;
    effect->files.before_status = -1;
    effect->files.after_status = -1;
    effect->files.persist_rc = -1;
    effect->files.persist_value = -1;
}

int hso7_files_effect_start(hso7_session *s, hso7_effect *effect, unsigned operation) {
    if (s->files == NULL) return HSO7_OK;
    int cleanup = operation == HSO7_FINALIZE || operation == HSO7_FINISH ||
                  operation == HSO7_CLOSE || operation == HSO7_OBSERVE ||
                  operation == HSO7_ACKNOWLEDGE;
    int rc = hso7_files_enter(s->files, cleanup);
    effect->files.before_status = rc;
    if (rc != SQLITE_OK) {
        hso7_quarantine(s);
        return HSO7_IDENTITY;
    }
    s->file_scoped = 1;
    effect->files.scope_started = 1;
    rc = hso7_files_check(s->files, s->database_handle, &effect->files.before);
    effect->files.before_status = rc;
    if (rc != SQLITE_OK) {
        hso7_quarantine(s);
        /* Only the original explicit cleanup/control operations may continue
         * against the retained handles. Quarantine denies a successful BODY
         * submission; it cannot authorize a COMMIT or open a replacement. */
        if (!cleanup) return HSO7_IDENTITY;
    }
    return HSO7_OK;
}

int hso7_files_effect_complete(hso7_session *s, hso7_effect *effect, int status) {
    if (!s->file_scoped) return status;
    int rc = hso7_files_check(s->files, s->database_handle, &effect->files.after);
    effect->files.after_status = rc;
    if (rc != SQLITE_OK) {
        /* The actual SQLite ACK and HIA result remain intact. In particular,
         * a known COMMIT is never replaced by compensating ROLLBACK here. */
        hso7_quarantine(s);
        if (status == HSO7_OK) status = HSO7_IDENTITY;
    }
    hso7_files_leave(s->files);
    s->file_scoped = 0;
    return status;
}

int hso7_files_opened(hso7_session *s, hso7_effect *effect) {
    if (s->files == NULL) return HSO7_OK;
    int rc = hso7_files_check(s->files, s->database_handle, &effect->files.after);
    effect->files.after_status = rc;
    if (rc != SQLITE_OK) {
        hso7_quarantine(s);
        return HSO7_IDENTITY;
    }
    int persist = 1;
    rc = sqlite3_file_control(s->database_handle, "main", SQLITE_FCNTL_PERSIST_WAL, &persist);
    effect->files.persist_rc = rc;
    effect->files.persist_value = persist;
    if (rc != SQLITE_OK) {
        effect->result.sqlite_rc = rc;
        hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    }
    if (rc != SQLITE_OK || persist != 1) {
        hso7_quarantine(s);
        return HSO7_POLICY;
    }
    return HSO7_OK;
}

int hso7_effect_files(const hso7_effect *effect, hso7_file_result *output) {
    if (effect == NULL || output == NULL) return HSO7_INVALID;
    *output = effect->files;
    return HSO7_OK;
}

uint64_t hso7_files_abi_probe(unsigned index) {
    const uint64_t values[] = {7, sizeof(hso7_file_observation), sizeof(hso7_file_result),
        offsetof(hso7_file_result, before), offsetof(hso7_file_result, after),
        sizeof(unsigned), 4};
    return index < sizeof(values) / sizeof(values[0]) ? values[index] : UINT64_MAX;
}
