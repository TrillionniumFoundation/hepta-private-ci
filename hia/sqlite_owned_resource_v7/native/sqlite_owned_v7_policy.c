#include "sqlite_owned_v7_internal.h"
#include <limits.h>

_Static_assert(CHAR_BIT == 8 && sizeof(uint64_t) == 8 && sizeof(size_t) == 8,
               "v7 qualification currently requires LP64 octets");
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "v7 qualification currently requires little endian"
#endif

int hso7_policy(hso7_session *s, unsigned event, uint64_t operation,
                 uint64_t kind, uint64_t code, uint64_t auxiliary) {
    uint64_t request[16] = {0}, response[19] = {0};
    memcpy(&request[0], "HIASTX07", 8);
    request[1] = 7; request[2] = event;
    memcpy(&request[3], s->expected.owner, 16);
    memcpy(&request[5], s->expected.database, 16);
    request[7] = operation;
    request[8] = s->policy[4];
    request[9] = kind; request[10] = code; request[11] = auxiliary;
    uint64_t returned = hso7_hia_settlement(request, sizeof(request), response,
        sizeof(response), s->policy_state, sizeof(s->policy_state));
    if (returned == UINT32_MAX - 2u) return HSO7_DENIED;
    if (returned != sizeof(response) || memcmp(response, "HIASTR07", 8) != 0 ||
        response[1] != 7) {
        s->quarantine = 1;
        (void)hso7_fence_commit_gate(s);
        return HSO7_POLICY;
    }
    memcpy(s->policy, response, sizeof(response));
    if (s->policy[7] != 0 && hso7_fence_commit_gate(s) != HSO7_OK)
        return HSO7_POLICY;
    return HSO7_OK;
}

int hso7_sync_cancel(hso7_session *s) {
    if (s->cancel != NULL && !s->cancel_applied &&
        atomic_load_explicit(&s->cancel->requested, memory_order_acquire)) {
        int status = hso7_policy(s, 3, s->policy[5], 0, 0, 0);
        if (status != HSO7_OK) return status;
        s->cancel_applied = 1;
    }
    return HSO7_OK;
}

void hso7_quarantine(hso7_session *s) {
    s->quarantine = 1;
    (void)hso7_fence_commit_gate(s);
    if (s->initialized) (void)hso7_policy(s, 5, s->policy[5], 0, 0, 0);
}

int hso7_body_admitted(const hso7_session *s) {
    return s->initialized && !s->quarantine && s->database_handle != NULL &&
        s->policy[2] == 2 && s->policy[7] == 0 && !s->body_failed;
}

/* The commit hook never re-enters SQLite, blocks, allocates, or decides a
 * business outcome. It reads the original shared gate and the one retained
 * token for this attempt; neither is a mirrored permission bit. */
static int commit_guard(void *argument) {
    hso7_session *s = argument;
    int cancelled = s->cancel != NULL &&
        atomic_load_explicit(&s->cancel->requested, memory_order_acquire);
    return hso7_commit_admitted(s) != HSO7_OK || cancelled;
}

static int active(const hso7_session *s) {
    return s->database_handle != NULL && !sqlite3_get_autocommit(s->database_handle);
}

/* Execute only the HIA-issued effect, exactly once. BODY is returned to the
 * fixed SQL adapter; it is never replaced with a synthetic successful ACK. */
static int settle(hso7_session *s, hso7_effect *effect) {
    while (s->policy[6] == 1 && s->policy[3] != 3) {
        unsigned action = (unsigned)s->policy[3];
        int status = hso7_sync_cancel(s);
        if (status != HSO7_OK) return status;
        if (action < 1 || action > 6 || action == 3 ||
            effect->result.transitions >= 8 || s->statement != NULL) {
            hso7_quarantine(s); return HSO7_POLICY;
        }
        /* sync_cancel returns issued=0; it cannot revoke or duplicate the
         * already selected effect whose actual ACK is still outstanding. */
        hso7_transition *trace = &effect->transitions[effect->result.transitions++];
        trace->action = action; trace->serial_before = s->policy[4];
        trace->transaction_active_before = active(s);
        effect->result.entered = 1;
        int rc;
        if (action == 6) {
            rc = sqlite3_close(s->database_handle);
            if (rc == SQLITE_OK) s->database_handle = NULL;
            else hso7_capture(effect, HSO7_CLOSE_ERROR, rc, s->database_handle);
        } else {
            static const char *const sql[] = {NULL, "BEGIN IMMEDIATE", "BEGIN DEFERRED",
                                             NULL, "COMMIT", "ROLLBACK"};
            rc = sqlite3_exec(s->database_handle, sql[action], NULL, NULL, NULL);
            hso7_capture(effect, action == 5 ? HSO7_ROLLBACK : HSO7_PRIMARY,
                         rc, s->database_handle);
        }
        trace->sqlite_rc = rc;
        trace->transaction_active_after = active(s);
        effect->result.sqlite_rc = rc;
        status = hso7_sync_cancel(s);
        if (status != HSO7_OK) return status;
        status = hso7_policy(s, 2, s->policy[5], rc == SQLITE_OK ? 0 : 1,
                             rc == SQLITE_OK ? 0 : (uint64_t)rc, (uint64_t)active(s));
        trace->serial_after = s->policy[4];
        memcpy(trace->policy_after, s->policy, sizeof(s->policy));
        if (status != HSO7_OK) return status;
        for (unsigned i = 0; i < 5; ++i) {
            if (effect->errors[i].capture_status >= 3) {
                hso7_quarantine(s); return HSO7_DATA_LOST;
            }
        }
    }
    return HSO7_OK;
}

int hso7_open(hso7_session *s, const hso7_expected *expected, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_OPEN, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (s->database_handle != NULL || s->initialized || s->quarantine)
        return hso7_complete(s, effect, HSO7_DENIED);
    status = hso7_commit_admitted(s);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    int flags = SQLITE_OPEN_URI | SQLITE_OPEN_READWRITE | SQLITE_OPEN_NOMUTEX |
                SQLITE_OPEN_PRIVATECACHE;
    effect->result.entered = 1;
    effect->result.open_flags = flags; effect->result.busy_timeout_ms = 5000;
    effect->result.open_stage = 1;
    int rc = sqlite3_open_v2(s->filename, &s->database_handle, flags, NULL);
    effect->result.sqlite_rc = rc;
    hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    if (rc == SQLITE_OK) {
        /* The real handle is protected before any initialization PRAGMA. */
        sqlite3_commit_hook(s->database_handle, commit_guard, s);
        status = hso7_files_opened(s, effect);
        if (status != HSO7_OK) return hso7_complete(s, effect, status);
        effect->result.open_stage = 2;
        rc = sqlite3_extended_result_codes(s->database_handle, 1);
        hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    }
    if (rc == SQLITE_OK) {
        effect->result.open_stage = 3;
        rc = sqlite3_busy_timeout(s->database_handle, 5000);
        hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    }
    /* All four current durable settings are explicit. This new initializer's
     * order is versioned; it is not relabelled as the missing v6 initializer. */
    static const char *const pragmas[] = {"PRAGMA foreign_keys=ON", "PRAGMA journal_mode=WAL",
                                         "PRAGMA synchronous=FULL", "PRAGMA recursive_triggers=ON"};
    for (unsigned i = 0; rc == SQLITE_OK && i < 4; ++i) {
        effect->result.open_stage = (int)i + 4;
        rc = sqlite3_exec(s->database_handle, pragmas[i], NULL, NULL, NULL);
        hso7_capture(effect, HSO7_PRIMARY, rc, s->database_handle);
    }
    effect->result.sqlite_rc = rc;
    if (rc == SQLITE_OK) {
        status = hso7_policy(s, 0, 0, 0, 0, 1);
        if (status == HSO7_OK) s->initialized = 1;
    }
    return hso7_complete(s, effect, status);
}

int hso7_begin(hso7_session *s, const hso7_expected *expected, uint64_t operation,
              int deferred, hso7_cancel *cancel, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_BEGIN, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (!s->initialized || s->quarantine || s->database_handle == NULL ||
        s->statement != NULL || cancel == NULL || (deferred != 0 && deferred != 1))
        return hso7_complete(s, effect, HSO7_DENIED);
    status = hso7_commit_admitted(s);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    status = hso7_sync_cancel(s);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    status = hso7_cancel_retain(cancel);
    if (status != HSO7_OK) return hso7_complete(s, effect, status);
    status = hso7_policy(s, 1, operation, 0, 0, (uint64_t)deferred);
    if (status != HSO7_OK) {
        hso7_cancel_release(cancel); return hso7_complete(s, effect, status);
    }
    hso7_cancel_release(s->cancel); s->cancel = cancel;
    s->cancel_applied = 0; s->body_failed = 0;
    status = settle(s, effect);
    return hso7_complete(s, effect, status);
}

int hso7_finish(hso7_session *s, const hso7_expected *expected, uint64_t kind,
               uint64_t code, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_FINISH, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (!s->initialized || s->statement != NULL || s->policy[2] != 2 || kind > 3 ||
        kind == 2 || (kind == 0 && (code != 0 || s->body_failed || s->quarantine)))
        return hso7_complete(s, effect, HSO7_DENIED);
    status = hso7_sync_cancel(s);
    if (status == HSO7_OK)
        status = hso7_policy(s, 2, s->policy[5], kind, code, (uint64_t)active(s));
    if (status == HSO7_OK) status = settle(s, effect);
    return hso7_complete(s, effect, status);
}

int hso7_close(hso7_session *s, const hso7_expected *expected, hso7_effect **output) {
    int status = hso7_start(s, expected, HSO7_CLOSE, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (!s->initialized) {
        /* Startup has no accepted transaction. Preserve its actual handle
         * until this explicit cleanup returns; never call close_v2. */
        if (s->database_handle != NULL) {
            effect->result.entered = 1;
            int rc = sqlite3_close(s->database_handle);
            effect->result.sqlite_rc = rc;
            if (rc == SQLITE_OK) s->database_handle = NULL;
            else hso7_capture(effect, HSO7_CLOSE_ERROR, rc, s->database_handle);
        }
        return hso7_complete(s, effect, HSO7_OK);
    }
    status = hso7_sync_cancel(s);
    if (status == HSO7_OK) status = hso7_policy(s, 4, s->policy[5], 0, 0, 0);
    if (status == HSO7_OK) status = settle(s, effect);
    return hso7_complete(s, effect, status);
}

static int control(hso7_session *s, const hso7_expected *expected, hso7_effect **output,
                    unsigned operation, unsigned event) {
    int status = hso7_start(s, expected, operation, output);
    if (status != HSO7_OK) return status;
    hso7_effect *effect = *output;
    if (!s->initialized) return hso7_complete(s, effect, HSO7_DENIED);
    status = hso7_sync_cancel(s);
    if (status == HSO7_OK) status = hso7_policy(s, event, s->policy[5], 0, 0, 0);
    if (status == HSO7_OK && event == 7) {
        hso7_cancel_release(s->cancel); s->cancel = NULL;
    }
    return hso7_complete(s, effect, status);
}
int hso7_observe(hso7_session *s, const hso7_expected *e, hso7_effect **o) {
    return control(s, e, o, HSO7_OBSERVE, 6);
}
int hso7_acknowledge(hso7_session *s, const hso7_expected *e, hso7_effect **o) {
    return control(s, e, o, HSO7_ACKNOWLEDGE, 7);
}
