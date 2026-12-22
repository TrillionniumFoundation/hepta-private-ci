/* New v6 qualification probe. All 28 frozen v5 bridge/test sources are unchanged. */
#include "hia_sqlite_bridge.h"
#include "hia_sqlite_error_capture.h"
#include "hia_sqlite_durable_open.h"
#include "hia_sqlite_insert_observation.h"
#include <sqlite3.h>
#include <stdint.h>
#include <stddef.h>

extern uint64_t sqlite_resource_state(const void *, uint64_t, void *, uint64_t, void *, uint64_t);

uint64_t hsb_rust_consumer_abi(uint32_t index) {
    const uint64_t fields[] = {
        1, sizeof(hsb_expected), sizeof(hsb_result), offsetof(hsb_result, state),
        offsetof(hsb_result, failed_bind_index), sizeof(hsb_bind_value),
        offsetof(hsb_bind_value, integer), sizeof(hsb_decode_error),
        sizeof(hsb_error_view), offsetof(hsb_error_view, message),
        sizeof(hsb_text_view), sizeof(int), sizeof(size_t),
        sizeof(hsb_durable_open_result),
        offsetof(hsb_durable_open_result, accepted_pending_state),
        offsetof(hsb_durable_open_result, open_flags),
        offsetof(hsb_durable_open_result, first_failure_stage),
        offsetof(hsb_durable_open_result, configuration_calls_succeeded),
        sizeof(hsb_insert_observation),
        offsetof(hsb_insert_observation, last_insert_rowid),
        offsetof(hsb_insert_observation, changes),
        offsetof(hsb_insert_observation, accepted_pending_state)
    };
    return index < sizeof(fields) / sizeof(fields[0]) ? fields[index] : UINT64_MAX;
}

/* These relocations reside in the same new image as the unchanged bridge.
 * Rust checks them against the actual dlmopen namespace and dladdr owner.
 * No SQLite function is called, no handle is transferred between providers.
 */
void *hsb_rust_consumer_import(uint32_t index) {
    switch (index) {
    case 0: return (void *)(uintptr_t)sqlite3_bind_int64;
    case 1: return (void *)(uintptr_t)sqlite3_bind_parameter_count;
    case 2: return (void *)(uintptr_t)sqlite3_bind_text64;
    case 3: return (void *)(uintptr_t)sqlite3_close;
    case 4: return (void *)(uintptr_t)sqlite3_column_count;
    case 5: return (void *)(uintptr_t)sqlite3_column_value;
    case 6: return (void *)(uintptr_t)sqlite3_errmsg;
    case 7: return (void *)(uintptr_t)sqlite3_exec;
    case 8: return (void *)(uintptr_t)sqlite3_extended_errcode;
    case 9: return (void *)(uintptr_t)sqlite3_finalize;
    case 10: return (void *)(uintptr_t)sqlite3_get_autocommit;
    case 11: return (void *)(uintptr_t)sqlite3_open_v2;
    case 12: return (void *)(uintptr_t)sqlite3_prepare_v2;
    case 13: return (void *)(uintptr_t)sqlite3_step;
    case 14: return (void *)(uintptr_t)sqlite3_value_blob;
    case 15: return (void *)(uintptr_t)sqlite3_value_bytes;
    case 16: return (void *)(uintptr_t)sqlite3_value_dup;
    case 17: return (void *)(uintptr_t)sqlite3_value_free;
    case 18: return (void *)(uintptr_t)sqlite3_value_int64;
    case 19: return (void *)(uintptr_t)sqlite3_value_type;
    case 20: return (void *)(uintptr_t)sqlite3_last_insert_rowid;
    case 21: return (void *)(uintptr_t)sqlite3_changes;
    case 22: return (void *)(uintptr_t)sqlite3_extended_result_codes;
    case 23: return (void *)(uintptr_t)sqlite3_busy_timeout;
    case 24: return (void *)(uintptr_t)sqlite_resource_state;
    default: return NULL;
    }
}
