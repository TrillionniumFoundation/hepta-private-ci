#include "sqlite_owned_v7_internal.h"
#include <limits.h>

int hso7_on_thread(const hso7_session *s) {
    return s != NULL && pthread_equal(s->thread, pthread_self());
}

int hso7_start(hso7_session *s, const hso7_expected *expected, unsigned operation,
               hso7_effect **output) {
    if (output == NULL) return HSO7_INVALID;
    *output = NULL;
    if (!hso7_on_thread(s)) return HSO7_WRONG_THREAD;
    if (expected == NULL) return HSO7_INVALID;
    /* Allocation precedes policy mutation and every SQLite effect. */
    hso7_effect *effect = calloc(1, sizeof(*effect));
    if (effect == NULL) return HSO7_ALLOCATION;
    *output = effect;
    effect->result.abi_version = 7;
    effect->result.operation = operation;
    effect->result.sqlite_rc = -1;
    hso7_files_effect_init(s, effect);
    if (memcmp(expected, &s->expected, sizeof(*expected)) != 0)
        return hso7_complete(s, effect, HSO7_STALE);
    if (s->expected.revision == UINT64_MAX)
        return hso7_complete(s, effect, HSO7_DENIED);
    ++s->expected.revision;
    int status = hso7_files_effect_start(s, effect, operation);
    return status == HSO7_OK ? status : hso7_complete(s, effect, status);
}

int hso7_complete(hso7_session *s, hso7_effect *effect, int status) {
    status = hso7_files_effect_complete(s, effect, status);
    /* Even startup/close failures must not report a complete observation if
     * its original SQLite error bytes could not be retained. */
    for (unsigned i = 0; i < 5; ++i) {
        if (effect->errors[i].capture_status >= 3) {
            effect->result.data_status = HSO7_DATA_LOST;
            hso7_quarantine(s);
            status = HSO7_DATA_LOST;
        }
    }
    effect->result.status = status;
    effect->result.revision = s->expected.revision;
    memcpy(effect->result.policy, s->policy, sizeof(s->policy));
    effect->result.connection_live = s->database_handle != NULL;
    effect->result.statement_live = s->statement != NULL;
    effect->result.transaction_active = s->database_handle != NULL &&
        !sqlite3_get_autocommit(s->database_handle);
    effect->result.policy_initialized = s->initialized;
    effect->result.statement_id = s->statement_id;
    effect->result.host_quarantine = s->quarantine;
    return status;
}

void hso7_capture(hso7_effect *effect, unsigned slot, int rc, sqlite3 *db) {
    struct hso7_owned_error *out = &effect->errors[slot];
    /* Each slot has one semantic owner. Never overwrite an earlier reason. */
    if (out->capture_status != 0) return;
    out->returned = rc;
    if (rc == SQLITE_OK || rc == SQLITE_ROW || rc == SQLITE_DONE) return;
    if (db == NULL) { out->capture_status = 2; return; }
    out->extended = sqlite3_extended_errcode(db);
    if (out->extended == 0) { out->capture_status = 3; return; }
    const char *text = sqlite3_errmsg(db);
    if (text == NULL) { out->capture_status = 4; return; }
    size_t bytes = strlen(text);
    if (bytes != 0) {
        out->message = malloc(bytes);
        if (out->message == NULL) { out->capture_status = 5; return; }
        memcpy(out->message, text, bytes);
    }
    out->message_bytes = bytes;
    out->capture_status = 1;
}

int hso7_effect_read(const hso7_effect *effect, hso7_snapshot *result) {
    if (effect == NULL || result == NULL) return HSO7_INVALID;
    *result = effect->result;
    return HSO7_OK;
}
int hso7_effect_error(const hso7_effect *effect, unsigned slot, hso7_error_view *view) {
    if (effect == NULL || slot >= 5 || view == NULL) return HSO7_INVALID;
    const struct hso7_owned_error *error = &effect->errors[slot];
    *view = (hso7_error_view){error->capture_status, error->returned, error->extended,
                             error->message, error->message_bytes};
    return HSO7_OK;
}
int hso7_effect_transition(const hso7_effect *effect, size_t index, hso7_transition *out) {
    if (effect == NULL || out == NULL || index >= effect->result.transitions)
        return HSO7_INVALID;
    *out = effect->transitions[index];
    return HSO7_OK;
}
void hso7_effect_release(hso7_effect *effect) {
    if (effect == NULL) return;
    for (unsigned i = 0; i < 5; ++i) free(effect->errors[i].message);
    free(effect);
}

int hso7_cancel_create(hso7_cancel **output) {
    if (output == NULL) return HSO7_INVALID;
    *output = calloc(1, sizeof(**output));
    if (*output == NULL) return HSO7_ALLOCATION;
    atomic_init(&(*output)->references, 1);
    atomic_init(&(*output)->requested, 0);
    return HSO7_OK;
}
int hso7_cancel_retain(hso7_cancel *token) {
    if (token == NULL) return HSO7_INVALID;
    unsigned previous = atomic_load_explicit(&token->references, memory_order_relaxed);
    for (;;) {
        if (previous == 0 || previous == UINT_MAX) return HSO7_RETAINED;
        if (atomic_compare_exchange_weak_explicit(&token->references, &previous,
            previous + 1, memory_order_relaxed, memory_order_relaxed)) return HSO7_OK;
    }
}
void hso7_cancel_request(hso7_cancel *token) {
    if (token != NULL) atomic_store_explicit(&token->requested, 1, memory_order_release);
}
void hso7_cancel_release(hso7_cancel *token) {
    if (token != NULL && atomic_fetch_sub_explicit(&token->references, 1,
                                                  memory_order_acq_rel) == 1) free(token);
}

uint64_t hso7_abi_probe(unsigned index) {
    const uint64_t values[] = {7, sizeof(hso7_expected), sizeof(hso7_snapshot),
        offsetof(hso7_snapshot, policy), sizeof(hso7_bind), sizeof(hso7_cell),
        sizeof(hso7_error_view), sizeof(void *), sizeof(size_t), sizeof(int),
        208, 152, 128, 10};
    return index < sizeof(values) / sizeof(values[0]) ? values[index] : UINT64_MAX;
}
const char *hso7_sqlite_version(void) { return sqlite3_libversion(); }
