/* Included by the bridge after SQLite/stdlib declarations. No external calls
 * are made from a view or release. Every message is copied before the next
 * SQLite call can change the connection's error storage.
 */
typedef struct {
    int status, returned, extended;
    unsigned char *message;
    size_t bytes;
} hsb_owned_error;
struct hsb_error_frame { hsb_owned_error slots[HSB_ERROR_SLOT_COUNT]; };

static int allocate_error_frame(hsb_error_frame **out) {
    if (out == NULL) return HSB_ARGUMENT;
    *out = NULL;
    hsb_error_frame *frame = calloc(1, sizeof(*frame));
    if (frame == NULL) return HSB_SYSTEM;
    for (size_t i = 0; i != HSB_ERROR_SLOT_COUNT; ++i) {
        frame->slots[i].returned = -1;
        frame->slots[i].extended = -1;
    }
    *out = frame;
    return HSB_OK;
}

static void capture_sqlite_error(hsb_error_frame *frame, enum hsb_error_slot slot,
                                  sqlite3 *connection, int returned) {
    if (frame == NULL) return; /* The existing v2 API performs no new calls. */
    hsb_owned_error *error = &frame->slots[slot];
    error->returned = returned;
    if (connection == NULL) { error->status = HSB_ERROR_NO_CONNECTION; return; }
    /* Exact original SqliteError::try_new order and code == 0 predicate. */
    error->extended = sqlite3_extended_errcode(connection);
    if (error->extended == 0) { error->status = HSB_ERROR_CODE_ZERO; return; }
    const char *message = sqlite3_errmsg(connection);
    if (message == NULL) { error->status = HSB_ERROR_MESSAGE_NULL; return; }
    size_t bytes = strlen(message);
    if (bytes != 0) {
        error->message = malloc(bytes);
        if (error->message == NULL) { error->status = HSB_ERROR_ALLOCATION_FAILED; return; }
        memcpy(error->message, message, bytes);
    }
    error->bytes = bytes;
    error->status = HSB_ERROR_CAPTURED;
}

int hsb_error_frame_read(const hsb_error_frame *frame, enum hsb_error_slot slot,
                         hsb_error_view *out) {
    static const unsigned char empty[] = "";
    if (frame == NULL || out == NULL || (unsigned int)slot >= (unsigned int)HSB_ERROR_SLOT_COUNT)
        return HSB_ARGUMENT;
    const hsb_owned_error *error = &frame->slots[slot];
    out->capture_status = error->status;
    out->sqlite_return_code = error->returned;
    out->sqlite_extended_code = error->extended;
    out->message = error->status == HSB_ERROR_CAPTURED && error->bytes == 0 ? empty : error->message;
    out->message_bytes = error->bytes;
    return HSB_OK;
}

void hsb_error_frame_release(hsb_error_frame *frame) {
    if (frame == NULL) return;
    for (size_t i = 0; i != HSB_ERROR_SLOT_COUNT; ++i) free(frame->slots[i].message);
    free(frame);
}
