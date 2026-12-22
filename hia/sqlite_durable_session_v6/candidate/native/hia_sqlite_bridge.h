#ifndef HEPTA_HIA_SQLITE_BRIDGE_V2_H
#define HEPTA_HIA_SQLITE_BRIDGE_V2_H
#include <stddef.h>
#include <stdint.h>
#include "hia_sqlite_reconcile_ids.h"

/* Transitional effect adapter, not a product writer or authority grant.
 * Caller must already hold the original complete owner/database authority.
 */
typedef struct hia_sqlite_bridge hia_sqlite_bridge;
typedef struct hsb_row hsb_row;
enum hsb_bind_kind { HSB_BIND_TEXT = 1, HSB_BIND_I64 = 2 };
typedef struct { const unsigned char *data; size_t bytes; } hsb_text_view;
typedef struct {
    enum hsb_bind_kind kind;
    hsb_text_view text;
    int64_t integer;
} hsb_bind_value;
enum hsb_data_status {
    HSB_DATA_NOT_USED = -1, HSB_DATA_OK = 0,
    HSB_DATA_ARGUMENT = 1, HSB_DATA_SQL_SHAPE = 2, HSB_DATA_BIND_FAILED = 3,
    HSB_DATA_ALLOCATION_FAILED = 4, HSB_DATA_VALUE_SNAPSHOT_FAILED = 5,
    HSB_DATA_COLUMN_RANGE = 6, HSB_DATA_TYPE_MISMATCH = 7,
    HSB_DATA_INVALID_UTF8 = 8, HSB_DATA_VALUE_BYTES_UNAVAILABLE = 9
};
typedef struct {
    int status, actual_sqlite_storage_type;
    size_t column_index, utf8_valid_up_to;
    int utf8_error_bytes; /* -1 means incomplete final UTF-8 sequence. */
} hsb_decode_error;
enum hia_sqlite_bridge_status {
    HSB_OK = 0, HSB_BUSY = 1, HSB_ARGUMENT = 2, HSB_POLICY_REFUSED = 3,
    HSB_POLICY_PROTOCOL = 4, HSB_NOT_QUARANTINED = 5,
    HSB_RESOURCES_OR_UNKNOWN_REMAIN = 6, HSB_SYSTEM = 7
};
enum hia_sqlite_bridge_call {
    HSB_OPEN = 1, HSB_BEGIN = 4, HSB_PREPARE = 7, HSB_STEP = 10,
    HSB_FINALIZE = 14, HSB_COMMIT = 17, HSB_ROLLBACK = 21, HSB_CLOSE = 23
};
typedef struct {
    uint64_t owner, database, revision, connection_generation;
    uint64_t transaction_generation, statement_generation, pending_ticket;
} hsb_expected;
typedef struct {
    uint32_t id;
    const unsigned char *sql;
    size_t sql_bytes;
} hsb_registered_statement;
typedef struct {
    int bridge_status;
    int sqlite_rc;          /* Original primary call result; -1 if not called. */
    int cleanup_sqlite_rc;  /* Actual extra finalize/close result, or -1. */
    uint64_t semantic_code, request_event, acknowledgement_event;
    uint64_t state[16];
    int physical_slots_known; /* False while a foreign call is outstanding. */
    int connection_slot_live, statement_slot_live;
    int data_status;       /* Separate from resource ACK and primary SQLite rc. */
    int bind_sqlite_rc;    /* Actual first failed bind rc, or OK after all binds. */
    size_t failed_bind_index; /* SQLite's one-based parameter index, zero if none. */
} hsb_result;

/* Inputs are independently trusted registry configuration, never request SQL.
 * Statements must be parameterless and must not control transactions, attach
 * databases, load extensions or escape the existing database policy. This first
 * bridge does not implement SQL-policy admission, binds or column reads.
 * The registered filename is an absolute UTF-8 existing-database path, never
 * SQLite :memory: or a URI. Exact SQL bytes are copied; calls select ids.
 * Numeric owner/database values
 * are opaque tokens bound by the original owner, never truncated identities.
 */
int hsb_create(uint64_t owner, uint64_t database,
               const unsigned char *registered_filename, size_t filename_bytes,
               const hsb_registered_statement *registered, size_t count,
               hia_sqlite_bridge **out);

/* Fixed original reconcile data profile. This neither grants authority nor
 * runs the business decision loop. The original ProductionDurableWriter remains
 * the sole production writer until its complete caller route is migrated.
 */
int hsb_create_reconcile(uint64_t owner, uint64_t database,
               const unsigned char *registered_filename, size_t filename_bytes,
               hia_sqlite_bridge **out);
int hsb_snapshot(hia_sqlite_bridge *, hsb_result *);
hsb_expected hsb_expected_from_result(const hsb_result *);

/* One SQLite call sequence per session. CANCEL may change the HIA policy while
 * it is in flight; never interrupt, early-free, callback or automatically retry.
 */
int hsb_call(hia_sqlite_bridge *, enum hia_sqlite_bridge_call, uint32_t statement_id,
             const hsb_expected *, hsb_result *);
int hsb_cancel(hia_sqlite_bridge *, const hsb_expected *, hsb_result *);

/* Borrow arguments unchanged until return. TEXT is an explicit UTF-8 byte span,
 * not a C string. The original caller retains business validation/error order;
 * this adapter never casts unsigned business integers to signed i64.
 * Prepare plus binding share the original PREPARING pending ticket.
 */
int hsb_prepare_reconcile(hia_sqlite_bridge *, enum hsb_reconcile_statement_id,
             const hsb_bind_value *, size_t, const hsb_expected *, hsb_result *);

/* Step plus row-value snapshot share the original STEPPING pending ticket.
 * *out is NULL for DONE/error or a detached immutable row for acknowledged ROW.
 * No sqlite3_value or statement pointer escapes. The caller owns the row until
 * hsb_row_release; getters borrow only that detached C allocation.
 * Check bridge status, ACK, sqlite_rc and data_status separately.
 */
int hsb_step_reconcile(hia_sqlite_bridge *, const hsb_expected *, hsb_result *, hsb_row **out);
size_t hsb_row_column_count(const hsb_row *);
uint32_t hsb_row_statement_id(const hsb_row *);
int hsb_row_storage_type(const hsb_row *, size_t, int *);
int hsb_row_read_i64(const hsb_row *, size_t, int64_t *, hsb_decode_error *);
int hsb_row_read_optional_i64(const hsb_row *, size_t, int *is_null, int64_t *, hsb_decode_error *);
int hsb_row_read_text(const hsb_row *, size_t, hsb_text_view *, hsb_decode_error *);
const char *hsb_reconcile_column_name(enum hsb_reconcile_statement_id, size_t);
void hsb_row_release(hsb_row *);

/* Actual original call must have returned. Dispose surviving physical slots,
 * then acknowledge. Unknown transaction outcome survives physical disposal.
 * No fabricated readback resolver is exposed: original operation readback is
 * required before that unresolved state can be retired or the session reused.
 */
int hsb_dispose_quarantine(hia_sqlite_bridge *, const hsb_expected *, hsb_result *);

/* No implicit database calls. Caller excludes concurrent session lifetime use.
 * Refuses live resources and unresolved outcomes rather than silently dropping.
 */
int hsb_destroy(hia_sqlite_bridge *);
#endif
