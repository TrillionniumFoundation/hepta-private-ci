#ifndef HEPTA_HIA_SQLITE_INSERT_OBSERVATION_V4_H
#define HEPTA_HIA_SQLITE_INSERT_OBSERVATION_V4_H
#include "hia_sqlite_error_capture.h"

/* Optional original SQL10 result observation, NOT a new write predicate or a
 * durable recovery/authority grant. Existing bridge/result/row ABIs are intact.
 */
enum hsb_insert_observation_status {
    HSB_INSERT_NOT_OBSERVED = 0,
    HSB_INSERT_OBSERVED_NONNEGATIVE = 1,
    HSB_INSERT_OBSERVED_NEGATIVE_CHANGES = 2
};
typedef struct {
    uint64_t version;             /* 1; fixed LP64 layout is 168 bytes. */
    uint64_t status;              /* enum hsb_insert_observation_status */
    uint64_t statement_id;        /* SQL10 when its STEP was admitted, else 0. */
    int64_t last_insert_rowid;    /* Actual signed original SQLite result. */
    int64_t changes;              /* Exact sign extension of sqlite3_changes. */
    uint64_t accepted_pending_state[16]; /* Actual state after STEP admission. */
} hsb_insert_observation;

/* Both outputs must be distinct writable objects borrowed until return; no
 * connection/statement/value pointer escapes. Observation is initialized even
 * for argument refusal. The accepted state is copied while the original bridge
 * mutex is held, before the original STEP and any concurrent CANCEL.
 *
 * Only fixed SQL10 + actual SQLITE_DONE reads last_insert_rowid, then changes,
 * before autocommit/ACK/next foreign use. Other SQL, ROW, failed/rejected STEP,
 * and every old API perform neither getter. Status NOT_OBSERVED does not mean 0.
 *
 * Nonnegative changes is a source fact only. In particular 0/non-1 does not
 * alter rc, ACK, data status, write acceptance or retry. A rowid alone never
 * proves an insert occurred. Negative changes is retained distinctly; locked
 * SQLx panics on the invalid int-to-u64 conversion, whose behavior this bridge
 * does not reproduce. Do not map that case to Some(0), success, or non-commit.
 *
 * A later CANCEL or UNKNOWN ACK leaves the original observed facts intact.
 * Consumers must also check the actual returned bridge/result/ACK and full
 * process/database/owner/generation/ticket provenance. Nothing here resolves
 * UNKNOWN, authenticates a persisted capsule, grants a writer, or performs SQL.
 */
int hsb_step_reconcile_observed(hia_sqlite_bridge *, const hsb_expected *,
    hsb_result *, hsb_row **out, hsb_insert_observation *observation);
int hsb_step_reconcile_observed_captured(hia_sqlite_bridge *, const hsb_expected *,
    hsb_result *, hsb_row **out, hsb_insert_observation *observation,
    hsb_error_frame **errors);
#endif
