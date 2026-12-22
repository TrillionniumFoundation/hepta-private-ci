#ifndef HEPTA_HIA_SQLITE_DURABLE_OPEN_V5_H
#define HEPTA_HIA_SQLITE_DURABLE_OPEN_V5_H
#include "hia_sqlite_error_capture.h"

/* Restricted existing-file connection profile, selected at construction.
 * The original state::open_durable_evidence_pool additionally allows CREATE;
 * this API deliberately does not. It does not implement cold installation,
 * SQLx's worker/pool/cache, URL options, extensions or arbitrary SQL.
 * A profile session refuses the generic OPEN route, including after CLOSE.
 */
enum hsb_durable_open_status {
    HSB_DURABLE_OPEN_NOT_ADMITTED = 0,
    HSB_DURABLE_OPEN_CALLS_RETURNED = 1
};
enum hsb_durable_open_failure_stage {
    HSB_DURABLE_OPEN_NO_FAILURE = 0,
    HSB_DURABLE_OPEN_OPEN_FAILURE = 1,
    HSB_DURABLE_OPEN_BUSY_TIMEOUT_FAILURE = 2,
    HSB_DURABLE_OPEN_PRAGMA_FAILURE = 3
};
typedef struct {
    uint64_t version;
    uint64_t status;
    uint64_t accepted_pending_state[16];
    int open_flags;
    int busy_timeout_ms;
    int open_had_handle;
    int extended_codes_called;
    int extended_codes_rc;
    int busy_timeout_called;
    int busy_timeout_rc;
    int pragmas_called;
    int pragmas_rc;
    int first_failure_stage;
    int first_failure_rc;
    int configuration_calls_succeeded;
} hsb_durable_open_result;

/* Source order: open_v2; extended_result_codes(1), whose return SQLx ignores;
 * busy_timeout(5000); one fixed journal/foreign-key/synchronous/recursive
 * PRAGMA string. The success flags record returned calls, not independent
 * attestations of effective settings, historical schema or append retention.
 *
 * result.sqlite_rc ALWAYS remains the actual open_v2 return. If initialization
 * fails after a successful open, first_failure_stage/rc and PRIMARY carry that
 * failure; CLEANUP carries a separate actual close failure. A consumer must
 * inspect this profile result, the original result/ACK and physical slots.
 * It must not reuse an Open-only SQLx error adapter that treats rc==0 as success.
 * NULL handle is reported separately, including the possible rc==0 case;
 * original SQLx maps any NULL open handle to its exact Io(OutOfMemory) object.
 *
 * The accepted state is copied before foreign calls. The frozen HIA policy
 * refuses CANCEL during OPENING (no active transaction); the refusal cannot
 * interrupt SQLite or free the borrowed handle. Normal transaction CANCEL
 * semantics remain unchanged. ACK uses the original pending ticket and the
 * latest admitted revision, without inventing a new OPEN-cancel transition.
 * No error, cleanup, absence or profile receipt proves business non-commit.
 */
int hsb_create_reconcile_durable_existing(uint64_t owner, uint64_t database,
    const unsigned char *filename, size_t filename_bytes, hia_sqlite_bridge **out);
int hsb_open_reconcile_durable_existing(hia_sqlite_bridge *, const hsb_expected *,
    hsb_result *, hsb_durable_open_result *, hsb_error_frame **errors);
#endif
