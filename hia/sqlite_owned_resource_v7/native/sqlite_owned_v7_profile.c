#include "sqlite_owned_v7_internal.h"

/* Additive readback interface 1. These are the original read-only profile
 * queries, not initialization setters. No authority is inferred from a row. */
int hso7_profile_query(hso7_session *s, const hso7_expected *expected,
                       unsigned field, hso7_effect **output, hso7_row **row) {
    if (row == NULL) return HSO7_INVALID;
    *row = NULL;
    int status = hso7_start(s, expected, HSO7_PROFILE, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (!s->initialized || s->quarantine || s->database_handle == NULL ||
        s->statement != NULL || s->policy[2] != 0 || s->policy[18] != 1 ||
        !sqlite3_get_autocommit(s->database_handle))
        return hso7_complete(s, effect, HSO7_DENIED);
    if (field < 1 || field > 2)
        return hso7_complete(s, effect, HSO7_INVALID);
    static const char *const queries[] = {"PRAGMA journal_mode", "PRAGMA synchronous"};
    effect->result.entered = 1;
    s->statement_id = field;
    s->statement_done = 0;
    int rc = sqlite3_prepare_v2(s->database_handle, queries[field - 1], -1,
                               &s->statement, NULL);
    effect->result.prepare_rc = rc;
    hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    if (rc == SQLITE_OK && (s->statement == NULL ||
        sqlite3_column_count(s->statement) != 1 ||
        sqlite3_bind_parameter_count(s->statement) != 0)) {
        status = HSO7_POLICY;
        hso7_quarantine(s);
    }
    if (rc == SQLITE_OK && status == HSO7_OK) {
        rc = sqlite3_step(s->statement);
        hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
        if (rc == SQLITE_ROW) {
            status = hso7_copy_row(s, row);
            if (status == HSO7_OK) {
                effect->result.row_count = 1;
                rc = sqlite3_step(s->statement);
                hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
                if (rc == SQLITE_ROW) {
                    effect->result.row_count = 2;
                    status = HSO7_POLICY;
                }
            }
            if (status != HSO7_OK) {
                effect->result.data_status = status;
                hso7_quarantine(s);
            }
        }
    }
    effect->result.sqlite_rc = rc;
    if (s->statement != NULL) {
        int cleanup = sqlite3_finalize(s->statement);
        s->statement = NULL;
        s->statement_done = 1;
        effect->result.finalize_rc = cleanup;
        hso7_capture(effect, HSO7_CLEANUP, cleanup, s->database_handle);
    }
    /* Profile failure never starts a transaction, manufactures its ACK or
     * erases the first SQLite reason. Ordinary SQL errors remain inspectable
     * and permit explicit cleanup; lost observations quarantine the owner. */
    return hso7_complete(s, effect, status);
}

uint64_t hso7_profile_abi_probe(unsigned index) {
    const uint64_t values[] = {7, 1, 2, HSO7_PROFILE, 4097};
    return index < sizeof(values) / sizeof(values[0]) ? values[index] : UINT64_MAX;
}
