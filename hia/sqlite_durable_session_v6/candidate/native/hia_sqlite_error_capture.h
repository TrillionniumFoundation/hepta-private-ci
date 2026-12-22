#ifndef HEPTA_HIA_SQLITE_ERROR_CAPTURE_V3_H
#define HEPTA_HIA_SQLITE_ERROR_CAPTURE_V3_H
#include "hia_sqlite_bridge.h"

/* Optional transitional capture. The frame is allocated before any effect,
 * then owned by the caller until hsb_error_frame_release. Existing v2 APIs
 * do not allocate a frame or call the new SQLite error accessors.
 * A frame owns copies; no SQLite error-message pointer escapes.
 */
typedef struct hsb_error_frame hsb_error_frame;
enum hsb_error_slot {
    HSB_ERROR_PRIMARY = 0,
    HSB_ERROR_BIND = 1,
    HSB_ERROR_CLEANUP = 2,
    HSB_ERROR_DISPOSE_FINALIZE = 3,
    HSB_ERROR_DISPOSE_CLOSE = 4,
    HSB_ERROR_SLOT_COUNT = 5
};
enum hsb_error_capture_status {
    HSB_ERROR_NOT_CALLED = 0,
    HSB_ERROR_CAPTURED = 1,
    HSB_ERROR_NO_CONNECTION = 2,
    HSB_ERROR_CODE_ZERO = 3,
    HSB_ERROR_MESSAGE_NULL = 4,
    HSB_ERROR_ALLOCATION_FAILED = 5
};
typedef struct {
    int capture_status;
    int sqlite_return_code;   /* Original call result, -1 when not observed. */
    int sqlite_extended_code; /* Same connection at the error point, or -1. */
    const unsigned char *message;
    size_t message_bytes;     /* Original CStr bytes, excluding terminator. */
} hsb_error_view;

/* Copies an immutable view. Message bytes remain owned by the frame. The
 * caller must exclude release while a view is borrowed. A complete capture
 * retains raw bytes; original String::from_utf8_lossy belongs to the consumer.
 * CODE_ZERO is an original SqliteError::new panic precondition failure, not
 * an invented ordinary SQL error. SQLITE_MISUSE and unlock-notify behavior
 * likewise require the original operation-specific consumer classification.
 */
int hsb_error_frame_read(const hsb_error_frame *, enum hsb_error_slot, hsb_error_view *);
void hsb_error_frame_release(hsb_error_frame *);

/* Raw owned TEXT bytes for the original Rust str::from_utf8 error object.
 * This checks NULL/type/copy status exactly like the existing typed getter,
 * but intentionally does not validate UTF-8. Borrow ends at row release.
 */
int hsb_row_read_text_bytes(const hsb_row *, size_t, hsb_text_view *, hsb_decode_error *);

/* *errors is set to NULL before allocation, or to one detached frame even if
 * the original policy/SQLite operation fails. Caller releases it exactly once.
 * If frame allocation fails, HSB_SYSTEM is returned before invoking the
 * original effect path. A later message-copy failure is recorded separately
 * and cannot overwrite the original SQLite rc, ACK, UNKNOWN or cleanup rc.
 */
int hsb_call_captured(hia_sqlite_bridge *, enum hia_sqlite_bridge_call, uint32_t,
                     const hsb_expected *, hsb_result *, hsb_error_frame **errors);
int hsb_prepare_reconcile_captured(hia_sqlite_bridge *, enum hsb_reconcile_statement_id,
                     const hsb_bind_value *, size_t, const hsb_expected *, hsb_result *,
                     hsb_error_frame **errors);
int hsb_step_reconcile_captured(hia_sqlite_bridge *, const hsb_expected *, hsb_result *,
                     hsb_row **out, hsb_error_frame **errors);
int hsb_dispose_quarantine_captured(hia_sqlite_bridge *, const hsb_expected *, hsb_result *,
                     hsb_error_frame **errors);
#endif
