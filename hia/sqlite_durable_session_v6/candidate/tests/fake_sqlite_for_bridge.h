#ifndef HEPTA_FAKE_SQLITE_BRIDGE_TEST_H
#define HEPTA_FAKE_SQLITE_BRIDGE_TEST_H
#include <stdint.h>
/* TEST DOUBLE ONLY; never link into product code. */
typedef struct {
    int open_rc, open_nonnull, begin_rc, begin_auto;
    int prepare_rc, prepare_nonnull, prepare_tail_complete, prepare_auto;
    int step_rc, step_auto, finalize_rc, finalize_auto;
    int commit_rc, commit_auto, rollback_rc, rollback_auto, close_rc;
    int block_step, block_commit;
    int opens, begins, prepares, steps, finalizes, commits, rollbacks, closes;
    int parameter_count, column_count, bind_fail_index, bind_rc, bind_auto, block_bind_index;
    int bind_calls, value_dup_calls, value_free_calls, value_dup_fail_call;
    int column_types[12], column_bytes[12];
    int64_t column_integers[12], bound_integers[13];
    const unsigned char *column_text[12];
    int bound_kinds[13];
    unsigned long long bound_text_bytes[13];
    unsigned char bound_text[13][256]; /* Fixture observation only; no product bound. */
    int error_code_override, error_extended_code;
    int cleanup_error_code_override, cleanup_extended_code;
    const char *error_message, *cleanup_error_message;
    int error_code_reads, error_message_reads;
    /* Optional INSERT observation fixture counters; no product API. */
    int metadata_track, metadata_clock, metadata_rowid_at, metadata_changes_at;
    int metadata_autocommit_at, metadata_rowid_reads, metadata_changes_reads;
    int metadata_changes;
    int64_t metadata_rowid;
    /* v5 profile-only facts. Legacy fixtures leave expected_durable_profile zero. */
    int expected_durable_profile, extended_codes_rc, busy_timeout_rc, pragma_rc, pragma_auto;
    int block_busy_timeout, block_pragmas, extended_codes_calls, busy_timeout_calls, pragma_calls;
    int observed_busy_ms, profile_clock, profile_open_at, profile_extended_at;
    int profile_busy_at, profile_pragma_at, profile_autocommit_at, profile_close_at;
    int profile_error_code_at, profile_error_message_at;
} fake_sqlite_control;
extern fake_sqlite_control fake_sqlite;
void fake_sqlite_reset(void);
void fake_sqlite_wait_blocked(void);
void fake_sqlite_release(void);
#endif
