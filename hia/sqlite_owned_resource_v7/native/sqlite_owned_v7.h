#ifndef HEPTA_SQLITE_OWNED_V7_H
#define HEPTA_SQLITE_OWNED_V7_H

/* Independent successor ABI. This is deliberately NOT the missing hsb/v6 ABI.
 * One actual OS thread owns a session. Only the separate cancellation token is
 * thread-safe. Tokens/generations correlate calls; none grant database authority.
 * Every mutating call allocates its detached effect before entering SQLite.
 * The caller must retain an effect, including failure, until it is acknowledged.
 */
#include <stddef.h>
#include <stdint.h>
#include "sqlite_owned_v7_files.h"

typedef struct hso7_session hso7_session;
typedef struct hso7_effect hso7_effect;
typedef struct hso7_row hso7_row;
typedef struct hso7_cancel hso7_cancel;

enum hso7_status {
    HSO7_OK = 0, HSO7_INVALID = -1, HSO7_ALLOCATION = -2,
    HSO7_WRONG_THREAD = -3, HSO7_STALE = -4, HSO7_DENIED = -5,
    HSO7_POLICY = -6, HSO7_DATA_LOST = -7, HSO7_RETAINED = -8,
    HSO7_IDENTITY = -9
};
enum hso7_operation {
    HSO7_OPEN = 1, HSO7_BEGIN = 2, HSO7_PREPARE = 3, HSO7_STEP = 4,
    HSO7_FINALIZE = 5, HSO7_FINISH = 6, HSO7_CLOSE = 7, HSO7_OBSERVE = 8,
    HSO7_ACKNOWLEDGE = 9, HSO7_PROFILE = 10
};
enum hso7_error_slot {
    HSO7_PRIMARY = 0, HSO7_BIND = 1, HSO7_CLEANUP = 2,
    HSO7_ROLLBACK = 3, HSO7_CLOSE_ERROR = 4
};
typedef struct {
    uint64_t owner[2], database[2], revision;
} hso7_expected;
typedef struct {
    int kind;                 /* 1 = UTF-8 byte span, 2 = signed i64. */
    const unsigned char *text;
    size_t text_bytes;
    int64_t integer;
} hso7_bind;
typedef struct {
    uint64_t abi_version, operation, revision;
    int status, entered, sqlite_rc, data_status;
    uint64_t policy[19];       /* Exact HIASTR07 response, including delivery ACK. */
    int connection_live, statement_live, transaction_active, policy_initialized;
    uint64_t statement_id, row_count;
    int64_t last_insert_rowid, changes;
    int open_flags, busy_timeout_ms, open_stage;
    int prepare_rc, bind_rc, finalize_rc, host_quarantine;
    size_t failed_bind_index, transitions;
} hso7_snapshot;
typedef struct {
    uint64_t action, serial_before, serial_after;
    int sqlite_rc, transaction_active_before, transaction_active_after;
    uint64_t policy_after[19];
} hso7_transition;
typedef struct {
    int capture_status;        /* 0 not called; 1 copied; 2 no handle; 3 zero;
                                 4 NULL message; 5 allocation failed. */
    int returned, extended;
    const unsigned char *message;
    size_t message_bytes;
} hso7_error_view;
typedef struct {
    int storage_class;        /* SQLite's original 1..5, before conversion. */
    int64_t integer;
    uint64_t real_bits;
    const unsigned char *bytes;
    size_t byte_count;
} hso7_cell;

/* Pure allocation. A successful create does not open a database or start HIA. */
int hso7_create(const unsigned char *, size_t, const uint64_t owner[2],
                const uint64_t database[2], hso7_session **);
/* The guarded creator borrows one stable context through successful destroy.
 * Both callbacks run on the session's owner thread. They must be bounded,
 * nonblocking, nonallocating, non-reentrant, and must not unwind across C.
 * allowed: exactly 1 permits a commit; 0 denies it; any other value is a fault.
 * fence: exactly 1 confirms permanent denial in the original shared gate.
 * C also requires the following allowed read to return 0. A failed callback
 * quarantines the session; it does not authorize releasing the context.
 * No database authority or identity is inferred from this callback contract.
 */
typedef int (*hso7_commit_allowed_fn)(void *);
typedef int (*hso7_commit_fence_fn)(void *);
/* Public retained-file allocation/destruction exports. The included file
 * header supplies the exact ownership and quiescence preconditions. */
int hso7_files_bind(const unsigned char *, size_t, int, int, int, int, hso7_files **);
/* A failed call with non-NULL output owns a construction incident. Fence and
 * retain the caller guard; destroy waits for all other bindings to retire. */
int hso7_files_open_owned(const unsigned char *, size_t, hso7_files **);
int hso7_files_destroy(hso7_files *);
int hso7_create_guarded(const unsigned char *, size_t, const uint64_t owner[2],
                        const uint64_t database[2], void *,
                        hso7_commit_allowed_fn, hso7_commit_fence_fn,
                        hso7_session **);
/* Success consumes this exact on-thread file binding; failure leaves it owned
 * by the caller. The same guarded context remains borrowed through destroy.
 * Production factories must use this creator after actual SQLx quiescence and
 * authority validation. Numeric owner/database tags grant neither property. */
int hso7_create_bound_guarded(const unsigned char *, size_t, const uint64_t owner[2],
                             const uint64_t database[2], hso7_files *, void *,
                             hso7_commit_allowed_fn, hso7_commit_fence_fn,
                             hso7_session **);
int hso7_expected_now(const hso7_session *, hso7_expected *);
int hso7_open(hso7_session *, const hso7_expected *, hso7_effect **);

/* The caller owns one token per attempted transaction; never reset/reuse it.
 * The session retains its own reference before BEGIN. Requesting cancellation
 * only stores an atomic bit. SQLite's bounded commit hook reads that same bit;
 * HIA consumes it on the owning thread at an acknowledged effect boundary.
 */
int hso7_cancel_create(hso7_cancel **);
int hso7_cancel_retain(hso7_cancel *);
void hso7_cancel_request(hso7_cancel *);
void hso7_cancel_release(hso7_cancel *);
int hso7_begin(hso7_session *, const hso7_expected *, uint64_t operation_id,
              int deferred, hso7_cancel *, hso7_effect **);
int hso7_prepare(hso7_session *, const hso7_expected *, unsigned statement_id,
                const hso7_bind *, size_t, hso7_effect **);
int hso7_step(hso7_session *, const hso7_expected *, hso7_effect **, hso7_row **);
int hso7_finalize(hso7_session *, const hso7_expected *, hso7_effect **);

/* A successful body submits its HIA ACK; HIA alone selects COMMIT or ROLLBACK.
 * A body error carries the original caller's category/code alongside the
 * detached SQLite frames. It does not replace the caller's typed error value.
 * An active statement must first be explicitly finalized. The complete
 * COMMIT/ROLLBACK/CLOSE observations remain in the same preallocated effect.
 */
int hso7_finish(hso7_session *, const hso7_expected *, uint64_t error_kind,
               uint64_t error_code, hso7_effect **);
int hso7_close(hso7_session *, const hso7_expected *, hso7_effect **);
int hso7_observe(hso7_session *, const hso7_expected *, hso7_effect **);
/* Only the real async recipient ACK authorizes this call. It never clears a
 * cancellation/UNKNOWN fence, and another BEGIN is denied before this ACK. */
int hso7_acknowledge(hso7_session *, const hso7_expected *, hso7_effect **);

int hso7_effect_read(const hso7_effect *, hso7_snapshot *);
int hso7_effect_error(const hso7_effect *, unsigned, hso7_error_view *);
int hso7_effect_transition(const hso7_effect *, size_t, hso7_transition *);
int hso7_effect_files(const hso7_effect *, hso7_file_result *);
void hso7_effect_release(hso7_effect *);
size_t hso7_row_columns(const hso7_row *);
int hso7_row_cell(const hso7_row *, size_t, hso7_cell *);
void hso7_row_release(hso7_row *);

/* Refuses live resources, unacknowledged close, and uncertain transactions.
 * After confirmed SQLite close it also releases the retained descriptors.
 * No SQLite calls, rollback, automatic retry, or authority recovery on destroy.
 */
int hso7_destroy(hso7_session *);
/* Additive profile interface revision 1. Field 1 reads journal_mode, field 2
 * reads synchronous. Only idle, recipient-acknowledged owned connections are
 * admitted. Returned rows/effects are detached and retain exact SQLite errors.
 * This neither sets a PRAGMA nor begins/current-validates a lease transaction.
 * The caller preserves verifier -> both profile reads -> profile decision ->
 * original DEFERRED lease query/validation -> actual settlement ACK ordering. */
int hso7_profile_query(hso7_session *, const hso7_expected *, unsigned field,
                       hso7_effect **, hso7_row **);
uint64_t hso7_profile_abi_probe(unsigned);
uint64_t hso7_abi_probe(unsigned);
uint64_t hso7_files_abi_probe(unsigned);
const char *hso7_sqlite_version(void);
#endif
