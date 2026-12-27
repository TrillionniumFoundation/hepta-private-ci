#include "sqlite_owned_v7_internal.h"
#include <limits.h>

static int captured(hso7_session *s, hso7_effect *effect) {
    for (unsigned i = 0; i < 5; ++i) {
        if (effect->errors[i].capture_status >= 3) {
            effect->result.data_status = HSO7_DATA_LOST;
            hso7_quarantine(s);
            return HSO7_DATA_LOST;
        }
    }
    return HSO7_OK;
}

int hso7_prepare(hso7_session *s, const hso7_expected *expected, unsigned id,
                const hso7_bind *bindings, size_t count, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_PREPARE, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    status = hso7_sync_cancel(s);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    if (!hso7_body_admitted(s) || s->statement != NULL)
        return hso7_complete(s, effect, HSO7_DENIED);
    if (id < 1 || id > 10 || bindings == NULL || count != hso7_statements[id - 1].parameters)
        return hso7_complete(s, effect, HSO7_INVALID);
    for (size_t i = 0; i < count; ++i) {
        if ((bindings[i].kind != 1 && bindings[i].kind != 2) ||
            (bindings[i].kind == 1 && ((bindings[i].text == NULL && bindings[i].text_bytes != 0) ||
                                     bindings[i].text_bytes > INT_MAX)))
            return hso7_complete(s, effect, HSO7_INVALID);
    }
    effect->result.entered = 1;
    s->statement_id = id; s->statement_done = 0;
    int rc = sqlite3_prepare_v2(s->database_handle, hso7_statements[id - 1].sql, -1,
                               &s->statement, NULL);
    effect->result.prepare_rc = rc;
    hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    if (rc == SQLITE_OK && (s->statement == NULL ||
        sqlite3_bind_parameter_count(s->statement) != (int)count)) {
        hso7_quarantine(s);
        return hso7_complete(s, effect, HSO7_POLICY);
    }
    for (size_t i = 0; rc == SQLITE_OK && i < count; ++i) {
        const hso7_bind *value = &bindings[i];
        if (value->kind == 1) {
            /* A zero-byte TEXT must remain TEXT, not NULL. Embedded NULs are
             * bound by exact length; the original byte span is never strlen'd. */
            const char *text = value->text_bytes == 0 ? "" : (const char *)value->text;
            rc = sqlite3_bind_text(s->statement, (int)i + 1, text,
                                   (int)value->text_bytes, SQLITE_TRANSIENT);
        } else {
            rc = sqlite3_bind_int64(s->statement, (int)i + 1, value->integer);
        }
        if (rc != SQLITE_OK) {
            effect->result.bind_rc = rc;
            effect->result.failed_bind_index = i + 1;
            hso7_capture(effect, HSO7_BIND, rc, s->database_handle);
        }
    }
    effect->result.sqlite_rc = rc;
    if (rc != SQLITE_OK) {
        s->body_failed = 1;
        if (s->statement != NULL) {
            int cleanup = sqlite3_finalize(s->statement);
            s->statement = NULL;
            effect->result.finalize_rc = cleanup;
            hso7_capture(effect, HSO7_CLEANUP, cleanup, s->database_handle);
        }
    }
    return hso7_complete(s, effect, captured(s, effect));
}

int hso7_step(hso7_session *s, const hso7_expected *expected, hso7_effect **output,
             hso7_row **row) {
    if (row == NULL) return HSO7_INVALID;
    *row = NULL;
    int status = hso7_start(s, expected, HSO7_STEP, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    status = hso7_sync_cancel(s);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    if (!hso7_body_admitted(s) || s->statement == NULL || s->statement_done)
        return hso7_complete(s, effect, HSO7_DENIED);
    effect->result.entered = 1;
    int rc = sqlite3_step(s->statement);
    effect->result.sqlite_rc = rc;
    hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    if (rc == SQLITE_ROW) {
        status = hso7_copy_row(s, row);
        if (status == HSO7_OK) effect->result.row_count = 1;
        else {
            effect->result.data_status = status;
            s->body_failed = 1;
            hso7_quarantine(s);
        }
    } else {
        /* sqlite3_step may auto-reset after DONE. Never allow a repeated
         * STEP to execute the completed INSERT a second time. */
        s->statement_done = 1;
        if (rc != SQLITE_DONE) s->body_failed = 1;
        if (rc == SQLITE_DONE && s->statement_id == 10) {
            effect->result.last_insert_rowid = sqlite3_last_insert_rowid(s->database_handle);
            effect->result.changes = sqlite3_changes64(s->database_handle);
        }
    }
    if (status == HSO7_OK) status = captured(s, effect);
    return hso7_complete(s, effect, status);
}

int hso7_finalize(hso7_session *s, const hso7_expected *expected, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_FINALIZE, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (s->statement == NULL) return hso7_complete(s, effect, HSO7_DENIED);
    /* Explicit cleanup is permitted after cancellation or a captured body
     * failure. Its result does not erase that original body/error frame. */
    effect->result.entered = 1;
    int rc = sqlite3_finalize(s->statement);
    s->statement = NULL; s->statement_done = 1;
    effect->result.sqlite_rc = rc; effect->result.finalize_rc = rc;
    hso7_capture(effect, HSO7_CLEANUP, rc, s->database_handle);
    if (rc != SQLITE_OK) s->body_failed = 1;
    return hso7_complete(s, effect, captured(s, effect));
}
