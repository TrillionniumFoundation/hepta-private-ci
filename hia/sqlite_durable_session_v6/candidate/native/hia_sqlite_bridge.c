/* Explicit transitional C effect bridge; actual HIA remains resource policy.
 * No new Core FFI opcode, SQL business writer, retry or authority transfer.
 */
#include "hia_sqlite_bridge.h"
#include "hia_sqlite_error_capture.h"
#include "hia_sqlite_insert_observation.h"
#include "hia_sqlite_durable_open.h"
#include <limits.h>
#include <pthread.h>
#include <sqlite3.h>
#include <stdlib.h>
#include <string.h>

#if !defined(__linux__) || !defined(__x86_64__)
#error "Only the qualified Linux x86-64 ABI is supported."
#endif
#if !defined(__BYTE_ORDER__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "The qualified little-endian target is required."
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(long) == 8 && sizeof(int) == 4,
               "SysV AMD64 LP64 ABI required");
_Static_assert(sizeof(hsb_durable_open_result) == 192,
               "The durable open v1 LP64 layout must remain exact");
_Static_assert(sizeof(hsb_insert_observation) == 168,
               "The insert observation v1 LP64 layout must remain exact");

/* Exactly one link-time HIA entry, not a caller supplied function pointer. */
#ifdef HIA_SQLITE_BRIDGE_DIRECT_POLICY
#define HSB_POLICY_ENTRY sqlite_resource_state
#else
#define HSB_POLICY_ENTRY codex_hia_sqlite_resource_state
#endif
extern uint64_t HSB_POLICY_ENTRY(const void *, uint64_t, void *, uint64_t,
                                 void *, uint64_t);
enum { STATE_WORDS = 16, REQUEST_BYTES = 200, REPLY_BYTES = 160,
       MAX_FILENAME_BYTES = 4096, MAX_SQL_BYTES = 4096, MAX_STATEMENTS = 32 };
enum { S_CONNECTION = 5, S_TRANSACTION = 7, S_STATEMENT = 10, S_PENDING = 14 };
enum { E_OPENED = 2, E_OPEN_FAILED = 3, E_BEGAN = 5, E_BEGIN_FAILED = 6,
       E_PREPARED = 8, E_PREPARE_FAILED = 9, E_ROW = 11, E_DONE = 12,
       E_STEP_FAILED = 13, E_FINALIZED = 15, E_CANCEL = 16,
       E_COMMITTED = 18, E_COMMIT_FAILED_ACTIVE = 19, E_ROLLED_BACK = 22,
       E_CLOSED = 24, E_UNKNOWN = 25, E_DISPOSED = 26 };
typedef struct { uint32_t id; unsigned char *sql; size_t bytes; } owned_statement;
#include "hia_sqlite_reconcile_registry.inc"
struct hia_sqlite_bridge {
    pthread_mutex_t mutex;
    uint64_t state[STATE_WORDS];
    sqlite3 *connection;
    sqlite3_stmt *statement;
    unsigned char *filename;
    owned_statement registered[MAX_STATEMENTS];
    size_t registered_count;
    int active_call, poisoned;
    int fixed_reconcile_profile;
    int durable_existing_profile;
    const hsb_reconcile_spec *active_spec;
};
#include "hia_sqlite_reconcile_values.inc"
#include "hia_sqlite_error_capture.inc"
#include "hia_sqlite_durable_open.inc"

static uint64_t read_le(const unsigned char *bytes) {
    uint64_t value = 0;
    for (unsigned int i = 0; i != 8; ++i) value |= (uint64_t)bytes[i] << (8 * i);
    return value;
}
static void write_le(unsigned char *bytes, uint64_t value) {
    for (unsigned int i = 0; i != 8; ++i) bytes[i] = (unsigned char)(value >> (8 * i));
}
static void result_init(hsb_result *result) {
    memset(result, 0, sizeof(*result));
    result->sqlite_rc = -1;
    result->cleanup_sqlite_rc = -1;
    result->data_status = HSB_DATA_NOT_USED;
    result->bind_sqlite_rc = -1;
}
static void insert_observation_init(hsb_insert_observation *observation) {
    if (observation == NULL) return;
    memset(observation, 0, sizeof(*observation));
    observation->version = 1;
}
static int finish_locked(hia_sqlite_bridge *bridge, hsb_result *result, int status) {
    result->bridge_status = status;
    memcpy(result->state, bridge->state, sizeof(result->state));
    result->physical_slots_known = !bridge->active_call;
    result->connection_slot_live = !bridge->active_call && bridge->connection != NULL;
    result->statement_slot_live = !bridge->active_call && bridge->statement != NULL;
    pthread_mutex_unlock(&bridge->mutex);
    return status;
}
static hsb_expected current_expected(const hia_sqlite_bridge *bridge) {
    hsb_expected expected = {bridge->state[1], bridge->state[2], bridge->state[3],
        bridge->state[4], bridge->state[6], bridge->state[9], bridge->state[14]};
    return expected;
}

/* Pure evaluation: do not install a conditional result before external facts.
 * Refusals must echo the complete original state unchanged.
 */
static int evaluate_locked(hia_sqlite_bridge *bridge, uint64_t event,
                            const hsb_expected *expected, uint64_t next[16],
                            hsb_result *result) {
    unsigned char request[REQUEST_BYTES] = {0}, before[REQUEST_BYTES], reply[REPLY_BYTES];
    for (size_t i = 0; i != STATE_WORDS; ++i) write_le(request + i * 8, bridge->state[i]);
    const uint64_t command[9] = {event, expected->owner, expected->database,
        expected->revision, expected->connection_generation,
        expected->transaction_generation, expected->statement_generation,
        expected->pending_ticket, 0};
    for (size_t i = 0; i != 9; ++i) write_le(request + (16 + i) * 8, command[i]);
    memcpy(before, request, sizeof(before));
    memset(reply, 0xa5, sizeof(reply));
    uint64_t raw = HSB_POLICY_ENTRY(request, sizeof(request), reply, sizeof(reply), NULL, 0);
    if (raw != REPLY_BYTES || memcmp(request, before, sizeof(request)) != 0
            || read_le(reply) != 1 || read_le(reply + 16) != event) {
        bridge->poisoned = 1;
        return HSB_POLICY_PROTOCOL;
    }
    result->semantic_code = read_le(reply + 8);
    for (size_t i = 0; i != STATE_WORDS; ++i) next[i] = read_le(reply + 32 + i * 8);
    if (next[0] != 1 || next[1] != bridge->state[1] || next[2] != bridge->state[2]
            || next[S_PENDING] != read_le(reply + 24)) {
        bridge->poisoned = 1;
        return HSB_POLICY_PROTOCOL;
    }
    if (result->semantic_code != 0) {
        if (result->semantic_code > 10 || memcmp(next, bridge->state, sizeof(bridge->state)) != 0) {
            bridge->poisoned = 1;
            return HSB_POLICY_PROTOCOL;
        }
        return HSB_POLICY_REFUSED;
    }
    return HSB_OK;
}
static int apply_locked(hia_sqlite_bridge *bridge, uint64_t event,
                         const hsb_expected *expected, hsb_result *result) {
    uint64_t next[16];
    int status = evaluate_locked(bridge, event, expected, next, result);
    if (status == HSB_OK) memcpy(bridge->state, next, sizeof(next));
    return status;
}

static int valid_utf8(const unsigned char *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        unsigned char a = s[i++];
        if (a == 0) return 0;
        if (a < 0x80) continue;
        unsigned int follow;
        uint32_t value;
        if (a >= 0xc2 && a <= 0xdf) { follow = 1; value = a & 0x1f; }
        else if (a >= 0xe0 && a <= 0xef) { follow = 2; value = a & 0x0f; }
        else if (a >= 0xf0 && a <= 0xf4) { follow = 3; value = a & 0x07; }
        else return 0;
        if (follow > n - i) return 0;
        for (unsigned int j = 0; j != follow; ++j) {
            unsigned char b = s[i++];
            if ((b & 0xc0) != 0x80) return 0;
            value = (value << 6) | (b & 0x3f);
        }
        if ((follow == 1 && value < 0x80) || (follow == 2 && value < 0x800)
                || (follow == 3 && value < 0x10000) || value > 0x10ffff
                || (value >= 0xd800 && value <= 0xdfff)) return 0;
    }
    return 1;
}
static unsigned char *copy_terminated(const unsigned char *source, size_t bytes) {
    unsigned char *result = malloc(bytes + 1);
    if (result != NULL) { memcpy(result, source, bytes); result[bytes] = 0; }
    return result;
}
static void free_configuration(hia_sqlite_bridge *bridge) {
    for (size_t i = 0; i != bridge->registered_count; ++i) free(bridge->registered[i].sql);
    free(bridge->filename);
}
int hsb_create(uint64_t owner, uint64_t database, const unsigned char *filename,
               size_t filename_bytes, const hsb_registered_statement *registered,
               size_t count, hia_sqlite_bridge **out) {
    if (out == NULL) return HSB_ARGUMENT;
    *out = NULL;
    if (owner == 0 || database == 0 || filename == NULL || filename_bytes == 0
            || filename_bytes > MAX_FILENAME_BYTES || !valid_utf8(filename, filename_bytes)
            || filename[0] != '/'
            || (filename_bytes >= 5 && memcmp(filename, "file:", 5) == 0)
            || count > MAX_STATEMENTS || (count != 0 && registered == NULL)) return HSB_ARGUMENT;
    for (size_t i = 0; i != count; ++i) {
        if (registered[i].id == 0 || registered[i].sql == NULL || registered[i].sql_bytes == 0
                || registered[i].sql_bytes > MAX_SQL_BYTES
                || !valid_utf8(registered[i].sql, registered[i].sql_bytes)) return HSB_ARGUMENT;
        for (size_t j = 0; j != i; ++j)
            if (registered[j].id == registered[i].id) return HSB_ARGUMENT;
    }
    hia_sqlite_bridge *bridge = calloc(1, sizeof(*bridge));
    if (bridge == NULL) return HSB_SYSTEM;
    bridge->filename = copy_terminated(filename, filename_bytes);
    if (bridge->filename == NULL) { free(bridge); return HSB_SYSTEM; }
    for (size_t i = 0; i != count; ++i) {
        bridge->registered[i].id = registered[i].id;
        bridge->registered[i].bytes = registered[i].sql_bytes;
        bridge->registered[i].sql = copy_terminated(registered[i].sql, registered[i].sql_bytes);
        if (bridge->registered[i].sql == NULL) { free_configuration(bridge); free(bridge); return HSB_SYSTEM; }
        bridge->registered_count++;
    }
    if (pthread_mutex_init(&bridge->mutex, NULL) != 0) {
        free_configuration(bridge); free(bridge); return HSB_SYSTEM;
    }
    bridge->state[0] = 1;
    bridge->state[1] = owner;
    bridge->state[2] = database;
    *out = bridge;
    return HSB_OK;
}
int hsb_create_reconcile(uint64_t owner, uint64_t database, const unsigned char *filename,
                         size_t filename_bytes, hia_sqlite_bridge **out) {
    if (out == NULL) return HSB_ARGUMENT;
    *out = NULL;
    hia_sqlite_bridge *bridge = NULL;
    int status = hsb_create(owner, database, filename, filename_bytes,
                           hsb_reconcile_registered, 10, &bridge);
    if (status != HSB_OK) return status;
    bridge->fixed_reconcile_profile = 1;
    *out = bridge;
    return HSB_OK;
}
int hsb_create_reconcile_durable_existing(uint64_t owner, uint64_t database,
                         const unsigned char *filename, size_t filename_bytes,
                         hia_sqlite_bridge **out) {
    int status = hsb_create_reconcile(owner, database, filename, filename_bytes, out);
    if (status == HSB_OK) (*out)->durable_existing_profile = 1;
    return status;
}
int hsb_snapshot(hia_sqlite_bridge *bridge, hsb_result *result) {
    if (bridge == NULL || result == NULL) return HSB_ARGUMENT;
    result_init(result);
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    return finish_locked(bridge, result, bridge->poisoned ? HSB_POLICY_PROTOCOL : HSB_OK);
}
hsb_expected hsb_expected_from_result(const hsb_result *result) {
    hsb_expected expected = {result->state[1], result->state[2], result->state[3],
        result->state[4], result->state[6], result->state[9], result->state[14]};
    return expected;
}
int hsb_cancel(hia_sqlite_bridge *bridge, const hsb_expected *expected, hsb_result *result) {
    if (bridge == NULL || expected == NULL || result == NULL) return HSB_ARGUMENT;
    result_init(result);
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    if (bridge->poisoned) return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
    result->request_event = E_CANCEL;
    int status = apply_locked(bridge, E_CANCEL, expected, result);
    return finish_locked(bridge, result, status);
}
static int trailing_whitespace(const unsigned char *sql, size_t length, const char *tail) {
    uintptr_t base = (uintptr_t)sql, end = base + length, at = (uintptr_t)tail;
    if (at < base || at > end) return 0;
    for (; at < end; ++at) {
        unsigned char value = *(const unsigned char *)at;
        if (value != ' ' && value != '\t' && value != '\n' && value != '\r'
                && value != '\v' && value != '\f') return 0;
    }
    return 1;
}

static int hsb_call_internal(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call call,
             uint32_t statement_id, const hsb_expected *expected, hsb_result *result,
             const hsb_bind_value *bindings, size_t bind_count, hsb_row **row_out, int fixed_mode,
             hsb_error_frame *errors, hsb_insert_observation *observation,
             hsb_durable_open_result *profile) {
    insert_observation_init(observation);
    durable_open_init(profile);
    if (bridge == NULL || expected == NULL || result == NULL) return HSB_ARGUMENT;
    if (row_out != NULL) *row_out = NULL;
    result_init(result);
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    if (bridge->poisoned) return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
    if (bridge->active_call) return finish_locked(bridge, result, HSB_BUSY);
    if (call != HSB_OPEN && call != HSB_BEGIN && call != HSB_PREPARE && call != HSB_STEP
            && call != HSB_FINALIZE && call != HSB_COMMIT && call != HSB_ROLLBACK && call != HSB_CLOSE)
        return finish_locked(bridge, result, HSB_ARGUMENT);
    /* A profile session must use the same initializer on every reopen. */
    if ((call == HSB_OPEN && ((bridge->durable_existing_profile != 0) != (profile != NULL)))
            || (call != HSB_OPEN && profile != NULL))
        return finish_locked(bridge, result, HSB_ARGUMENT);
    owned_statement *sql = NULL;
    if (call == HSB_PREPARE) {
        for (size_t i = 0; i != bridge->registered_count; ++i)
            if (bridge->registered[i].id == statement_id) sql = &bridge->registered[i];
        if (sql == NULL) return finish_locked(bridge, result, HSB_ARGUMENT);
    } else if (statement_id != 0) return finish_locked(bridge, result, HSB_ARGUMENT);
    const hsb_reconcile_spec *spec = NULL;
    if (fixed_mode != 0) {
        if (!bridge->fixed_reconcile_profile || (fixed_mode == 1 && call != HSB_PREPARE)
                || (fixed_mode == 2 && (call != HSB_STEP || row_out == NULL)))
            return finish_locked(bridge, result, HSB_ARGUMENT);
        /* Validate the original scope/revision/state before adapter arguments;
         * this preview never installs a transition or performs a SQLite call. */
        uint64_t preview[16];
        int checked = evaluate_locked(bridge, (uint64_t)call, expected, preview, result);
        if (checked != HSB_OK) return finish_locked(bridge, result, checked);
        if (fixed_mode == 1) {
            spec = reconcile_spec(statement_id);
            if (spec == NULL || bind_count != spec->bind_count || bindings == NULL)
                return finish_locked(bridge, result, HSB_ARGUMENT);
            for (size_t i = 0; i != bind_count; ++i) {
                if (bindings[i].kind != spec->bind_kinds[i]
                        || (bindings[i].kind == HSB_BIND_TEXT
                            && bindings[i].text.bytes != 0 && bindings[i].text.data == NULL))
                    return finish_locked(bridge, result, HSB_ARGUMENT);
            }
            if (statement_id == HSB_RECONCILE_LOAD_LEASE_CHAIN && bindings[1].integer != 4097)
                return finish_locked(bridge, result, HSB_ARGUMENT);
        } else {
            spec = bridge->active_spec;
            if (spec == NULL) {
                bridge->poisoned = 1;
                return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
            }
        }
    } else if (bridge->fixed_reconcile_profile && (call == HSB_PREPARE || call == HSB_STEP)) {
        /* No generic path may bypass fixed binding or detached row capture. */
        return finish_locked(bridge, result, HSB_ARGUMENT);
    }
    result->request_event = (uint64_t)call;
    int status = apply_locked(bridge, (uint64_t)call, expected, result);
    if (status != HSB_OK) return finish_locked(bridge, result, status);
    uint64_t ticket = bridge->state[S_PENDING];
    if (profile != NULL)
        memcpy(profile->accepted_pending_state, bridge->state, sizeof(bridge->state));
    if (observation != NULL && fixed_mode == 2 && spec != NULL
            && spec->id == HSB_RECONCILE_INSERT_EVENT) {
        observation->statement_id = HSB_RECONCILE_INSERT_EVENT;
        memcpy(observation->accepted_pending_state, bridge->state, sizeof(bridge->state));
    }
    sqlite3 *connection = bridge->connection;
    sqlite3_stmt *statement = bridge->statement;
    bridge->active_call = 1; /* Accepted in-memory state installed before effects. */
    pthread_mutex_unlock(&bridge->mutex);

    uint64_t acknowledgement = E_UNKNOWN;
    int rc = -1, cleanup = -1;
    hsb_row *detached_row = NULL;
    switch (call) {
    case HSB_OPEN:
        if (profile != NULL) {
            acknowledgement = durable_open_provider(bridge->filename, &connection,
                &rc, &cleanup, profile, errors);
            break;
        }
        rc = sqlite3_open_v2((const char *)bridge->filename, &connection,
                            SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX, NULL);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (rc == SQLITE_OK && connection != NULL && sqlite3_get_autocommit(connection) != 0)
            acknowledgement = E_OPENED;
        else if (rc != SQLITE_OK) {
            if (connection != NULL) {
                cleanup = sqlite3_close(connection);
                if (cleanup != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_CLEANUP, connection, cleanup);
                if (cleanup == SQLITE_OK) connection = NULL;
            }
            if (connection == NULL) acknowledgement = E_OPEN_FAILED;
        }
        break;
    case HSB_BEGIN:
        rc = sqlite3_exec(connection, "BEGIN IMMEDIATE", NULL, NULL, NULL);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (sqlite3_get_autocommit(connection) == 0) {
            if (rc == SQLITE_OK) acknowledgement = E_BEGAN;
        } else if (rc != SQLITE_OK) acknowledgement = E_BEGIN_FAILED;
        break;
    case HSB_PREPARE: {
        const char *tail = NULL;
        rc = sqlite3_prepare_v2(connection, (const char *)sql->sql, (int)sql->bytes + 1,
                                &statement, &tail);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        int valid = rc == SQLITE_OK && statement != NULL
                    && trailing_whitespace(sql->sql, sql->bytes, tail);
        if (spec != NULL && valid) {
            if (sqlite3_bind_parameter_count(statement) != (int)spec->bind_count
                    || sqlite3_column_count(statement) != (int)spec->column_count) {
                valid = 0;
                result->data_status = HSB_DATA_SQL_SHAPE;
            } else {
                result->data_status = HSB_DATA_OK;
                result->bind_sqlite_rc = SQLITE_OK;
                for (size_t i = 0; i != bind_count; ++i) {
                    int bound;
                    if (bindings[i].kind == HSB_BIND_I64)
                        bound = sqlite3_bind_int64(statement, (int)i + 1, bindings[i].integer);
                    else {
                        const char *bytes = bindings[i].text.bytes == 0 ? ""
                            : (const char *)bindings[i].text.data;
                        bound = sqlite3_bind_text64(statement, (int)i + 1, bytes,
                            (sqlite3_uint64)bindings[i].text.bytes, SQLITE_TRANSIENT, SQLITE_UTF8);
                    }
                    if (bound != SQLITE_OK) {
                        capture_sqlite_error(errors, HSB_ERROR_BIND, connection, bound);
                        result->bind_sqlite_rc = bound;
                        result->failed_bind_index = i + 1;
                        result->data_status = HSB_DATA_BIND_FAILED;
                        valid = 0;
                        break;
                    }
                }
            }
        } else if (spec != NULL && rc == SQLITE_OK) result->data_status = HSB_DATA_SQL_SHAPE;
        if (!valid && statement != NULL) {
            cleanup = sqlite3_finalize(statement);
            statement = NULL; /* Finalize disposes on every returned result. */
            if (cleanup != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_CLEANUP, connection, cleanup);
        }
        if (sqlite3_get_autocommit(connection) == 0)
            acknowledgement = valid ? E_PREPARED : E_PREPARE_FAILED;
        break;
    }
    case HSB_STEP:
        rc = sqlite3_step(statement);
        if (observation != NULL && spec != NULL
                && spec->id == HSB_RECONCILE_INSERT_EVENT && rc == SQLITE_DONE) {
            /* Original SQLx ExecuteIter DONE order. active_call still excludes
             * every other foreign use of this connection; CANCEL is policy only.
             * These are observations, never additional write/ACK predicates. */
            sqlite3_int64 rowid = sqlite3_last_insert_rowid(connection);
            int changes = sqlite3_changes(connection);
            observation->last_insert_rowid = (int64_t)rowid;
            observation->changes = (int64_t)changes;
            observation->status = changes < 0 ? HSB_INSERT_OBSERVED_NEGATIVE_CHANGES
                                              : HSB_INSERT_OBSERVED_NONNEGATIVE;
        }
        if (rc != SQLITE_ROW && rc != SQLITE_DONE)
            capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (spec != NULL) {
            if (rc == SQLITE_ROW) result->data_status = copy_reconcile_row(statement, spec, &detached_row);
            else if (rc == SQLITE_DONE) result->data_status = HSB_DATA_OK;
        }
        if (sqlite3_get_autocommit(connection) == 0)
            acknowledgement = rc == SQLITE_ROW ? E_ROW : rc == SQLITE_DONE ? E_DONE : E_STEP_FAILED;
        break;
    case HSB_FINALIZE:
        rc = sqlite3_finalize(statement);
        statement = NULL;
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (sqlite3_get_autocommit(connection) == 0) acknowledgement = E_FINALIZED;
        break;
    case HSB_COMMIT:
        rc = sqlite3_exec(connection, "COMMIT", NULL, NULL, NULL);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (sqlite3_get_autocommit(connection) == 0) {
            if (rc != SQLITE_OK) acknowledgement = E_COMMIT_FAILED_ACTIVE;
        } else if (rc == SQLITE_OK) acknowledgement = E_COMMITTED;
        /* Error + autocommit cannot prove business non-commit: quarantine. */
        break;
    case HSB_ROLLBACK:
        rc = sqlite3_exec(connection, "ROLLBACK", NULL, NULL, NULL);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (rc == SQLITE_OK && sqlite3_get_autocommit(connection) != 0) acknowledgement = E_ROLLED_BACK;
        break;
    case HSB_CLOSE:
        rc = sqlite3_close(connection);
        if (rc != SQLITE_OK) capture_sqlite_error(errors, HSB_ERROR_PRIMARY, connection, rc);
        if (rc == SQLITE_OK) { connection = NULL; acknowledgement = E_CLOSED; }
        break;
    }

    /* While the synchronous foreign call is running, cancellation may change
     * revision/flag only. It cannot free a handle, change a parent or this ticket.
     */
    if (pthread_mutex_lock(&bridge->mutex) != 0) {
        hsb_row_release(detached_row);
        return HSB_SYSTEM;
    }
    bridge->connection = connection;
    bridge->statement = statement;
    if (call == HSB_PREPARE) bridge->active_spec = statement == NULL ? NULL : spec;
    if (statement == NULL) bridge->active_spec = NULL;
    bridge->active_call = 0;
    result->sqlite_rc = rc;
    result->cleanup_sqlite_rc = cleanup;
    result->acknowledgement_event = acknowledgement;
    if (bridge->poisoned || bridge->state[S_PENDING] != ticket) {
        bridge->poisoned = 1;
        hsb_row_release(detached_row);
        return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
    }
    hsb_expected latest = current_expected(bridge);
    status = apply_locked(bridge, acknowledgement, &latest, result);
    if (status != HSB_OK) bridge->poisoned = 1;
    if (status == HSB_OK && acknowledgement == E_ROW && row_out != NULL)
        *row_out = detached_row;
    else hsb_row_release(detached_row);
    return finish_locked(bridge, result, status);
}

int hsb_open_reconcile_durable_existing(hia_sqlite_bridge *bridge,
             const hsb_expected *expected, hsb_result *result,
             hsb_durable_open_result *profile, hsb_error_frame **errors) {
    durable_open_init(profile);
    if (errors != NULL) *errors = NULL;
    if (profile == NULL) return HSB_ARGUMENT;
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_call_internal(bridge, HSB_OPEN, 0, expected, result,
                            NULL, 0, NULL, 0, *errors, NULL, profile);
}

int hsb_call(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call call,
             uint32_t statement_id, const hsb_expected *expected, hsb_result *result) {
    return hsb_call_internal(bridge, call, statement_id, expected, result, NULL, 0, NULL, 0, NULL, NULL, NULL);
}
int hsb_prepare_reconcile(hia_sqlite_bridge *bridge, enum hsb_reconcile_statement_id id,
             const hsb_bind_value *bindings, size_t count, const hsb_expected *expected, hsb_result *result) {
    return hsb_call_internal(bridge, HSB_PREPARE, (uint32_t)id, expected, result, bindings, count, NULL, 1, NULL, NULL, NULL);
}
int hsb_step_reconcile(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                        hsb_result *result, hsb_row **out) {
    if (out == NULL) return HSB_ARGUMENT;
    return hsb_call_internal(bridge, HSB_STEP, 0, expected, result, NULL, 0, out, 2, NULL, NULL, NULL);
}

static int hsb_dispose_quarantine_internal(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                           hsb_result *result, hsb_error_frame *errors) {
    if (bridge == NULL || expected == NULL || result == NULL) return HSB_ARGUMENT;
    result_init(result);
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    if (bridge->poisoned) return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
    if (bridge->active_call) return finish_locked(bridge, result, HSB_BUSY);
    /* Conditional preview; no disposal ACK is installed before actual facts.
     * It checks expected scope/epoch and the original policy cleanup headroom.
     */
    uint64_t proposed[16];
    int status = evaluate_locked(bridge, E_DISPOSED, expected, proposed, result);
    if (status != HSB_OK) return finish_locked(bridge, result, status);
    if (bridge->state[S_CONNECTION] != 4) return finish_locked(bridge, result, HSB_NOT_QUARANTINED);
    sqlite3 *connection = bridge->connection;
    sqlite3_stmt *statement = bridge->statement;
    uint64_t before[16];
    memcpy(before, bridge->state, sizeof(before));
    bridge->active_call = 1;
    pthread_mutex_unlock(&bridge->mutex);
    int finalize_rc = -1, close_rc = -1;
    if (statement != NULL) {
        finalize_rc = sqlite3_finalize(statement);
        statement = NULL;
        if (finalize_rc != SQLITE_OK)
            capture_sqlite_error(errors, HSB_ERROR_DISPOSE_FINALIZE, connection, finalize_rc);
    }
    if (connection != NULL) {
        close_rc = sqlite3_close(connection);
        if (close_rc != SQLITE_OK)
            capture_sqlite_error(errors, HSB_ERROR_DISPOSE_CLOSE, connection, close_rc);
        if (close_rc == SQLITE_OK) connection = NULL;
    }
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    bridge->connection = connection;
    bridge->statement = statement;
    if (statement == NULL) bridge->active_spec = NULL;
    bridge->active_call = 0;
    result->request_event = E_DISPOSED;
    result->sqlite_rc = close_rc;
    result->cleanup_sqlite_rc = finalize_rc;
    if (bridge->poisoned || memcmp(before, bridge->state, sizeof(before)) != 0) {
        bridge->poisoned = 1;
        return finish_locked(bridge, result, HSB_POLICY_PROTOCOL);
    }
    if (connection != NULL) return finish_locked(bridge, result, HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    /* Both handles are gone and the synchronous call's quiescence is known. */
    hsb_expected latest = current_expected(bridge);
    status = apply_locked(bridge, E_DISPOSED, &latest, result);
    result->acknowledgement_event = E_DISPOSED;
    if (status != HSB_OK) bridge->poisoned = 1;
    return finish_locked(bridge, result, status);
}

int hsb_dispose_quarantine(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                           hsb_result *result) {
    return hsb_dispose_quarantine_internal(bridge, expected, result, NULL);
}

int hsb_call_captured(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call call,
                      uint32_t statement_id, const hsb_expected *expected, hsb_result *result,
                      hsb_error_frame **errors) {
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_call_internal(bridge, call, statement_id, expected, result, NULL, 0, NULL, 0, *errors, NULL, NULL);
}
int hsb_prepare_reconcile_captured(hia_sqlite_bridge *bridge, enum hsb_reconcile_statement_id id,
                      const hsb_bind_value *bindings, size_t count, const hsb_expected *expected,
                      hsb_result *result, hsb_error_frame **errors) {
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_call_internal(bridge, HSB_PREPARE, (uint32_t)id, expected, result, bindings, count, NULL, 1, *errors, NULL, NULL);
}
int hsb_step_reconcile_captured(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                      hsb_result *result, hsb_row **out, hsb_error_frame **errors) {
    if (errors == NULL) return HSB_ARGUMENT;
    *errors = NULL;
    if (out == NULL) return HSB_ARGUMENT;
    *out = NULL;
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_call_internal(bridge, HSB_STEP, 0, expected, result, NULL, 0, out, 2, *errors, NULL, NULL);
}
int hsb_step_reconcile_observed(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                      hsb_result *result, hsb_row **out, hsb_insert_observation *observation) {
    insert_observation_init(observation);
    if (out != NULL) *out = NULL;
    if (out == NULL || observation == NULL) return HSB_ARGUMENT;
    return hsb_call_internal(bridge, HSB_STEP, 0, expected, result, NULL, 0, out, 2, NULL, observation, NULL);
}
int hsb_step_reconcile_observed_captured(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                      hsb_result *result, hsb_row **out, hsb_insert_observation *observation,
                      hsb_error_frame **errors) {
    insert_observation_init(observation);
    if (out != NULL) *out = NULL;
    if (errors != NULL) *errors = NULL;
    if (out == NULL || observation == NULL || errors == NULL) return HSB_ARGUMENT;
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_call_internal(bridge, HSB_STEP, 0, expected, result, NULL, 0, out, 2, *errors, observation, NULL);
}
int hsb_dispose_quarantine_captured(hia_sqlite_bridge *bridge, const hsb_expected *expected,
                      hsb_result *result, hsb_error_frame **errors) {
    int status = allocate_error_frame(errors);
    if (status != HSB_OK) return status;
    return hsb_dispose_quarantine_internal(bridge, expected, result, *errors);
}

int hsb_destroy(hia_sqlite_bridge *bridge) {
    if (bridge == NULL) return HSB_ARGUMENT;
    if (pthread_mutex_lock(&bridge->mutex) != 0) return HSB_SYSTEM;
    if (bridge->active_call || bridge->poisoned || bridge->connection != NULL || bridge->statement != NULL
            || bridge->state[S_CONNECTION] != 0 || bridge->state[S_TRANSACTION] != 0
            || bridge->state[S_STATEMENT] != 0 || bridge->state[S_PENDING] != 0) {
        pthread_mutex_unlock(&bridge->mutex);
        return HSB_RESOURCES_OR_UNKNOWN_REMAIN;
    }
    pthread_mutex_unlock(&bridge->mutex);
    if (pthread_mutex_destroy(&bridge->mutex) != 0) return HSB_SYSTEM;
    free_configuration(bridge);
    free(bridge);
    return HSB_OK;
}
