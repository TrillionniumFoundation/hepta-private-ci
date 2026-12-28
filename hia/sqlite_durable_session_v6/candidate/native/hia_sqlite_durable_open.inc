/* Included only by the bridge after its error-capture implementation.
 * The fixed original IndexMap emits these non-None values in this order.
 * No caller-controlled PRAGMA, SQL text, callback or VFS is accepted.
 */
static const char hsb_durable_pragmas[] =
    "PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON; "
    "PRAGMA synchronous = FULL; PRAGMA recursive_triggers = ON; ";
static void durable_open_init(hsb_durable_open_result *profile) {
    if (profile == NULL) return;
    memset(profile, 0, sizeof(*profile));
    profile->version = 1;
    profile->extended_codes_rc = -1;
    profile->busy_timeout_rc = -1;
    profile->pragmas_rc = -1;
    profile->first_failure_rc = -1;
}
static uint64_t durable_open_provider(const unsigned char *filename,
    sqlite3 **connection, int *open_rc, int *cleanup_rc,
    hsb_durable_open_result *profile, hsb_error_frame *errors) {
    profile->open_flags = SQLITE_OPEN_URI | SQLITE_OPEN_NOMUTEX
        | SQLITE_OPEN_PRIVATECACHE | SQLITE_OPEN_READWRITE;
    profile->busy_timeout_ms = 5000;
    *open_rc = sqlite3_open_v2((const char *)filename, connection,
                               profile->open_flags, NULL);
    profile->open_had_handle = *connection != NULL;
    if (*open_rc != SQLITE_OK)
        capture_sqlite_error(errors, HSB_ERROR_PRIMARY, *connection, *open_rc);
    if (*connection == NULL || *open_rc != SQLITE_OK) {
        profile->first_failure_stage = HSB_DURABLE_OPEN_OPEN_FAILURE;
        profile->first_failure_rc = *open_rc;
    } else {
        profile->extended_codes_called = 1;
        profile->extended_codes_rc = sqlite3_extended_result_codes(*connection, 1);
        /* ConnectionHandle::open intentionally ignores this return. Record it
         * without inventing a new original connection-acceptance predicate. */
        profile->busy_timeout_called = 1;
        profile->busy_timeout_rc = sqlite3_busy_timeout(*connection, 5000);
        if (profile->busy_timeout_rc != SQLITE_OK) {
            capture_sqlite_error(errors, HSB_ERROR_PRIMARY, *connection,
                                 profile->busy_timeout_rc);
            profile->first_failure_stage = HSB_DURABLE_OPEN_BUSY_TIMEOUT_FAILURE;
            profile->first_failure_rc = profile->busy_timeout_rc;
        } else {
            profile->pragmas_called = 1;
            profile->pragmas_rc = sqlite3_exec(*connection, hsb_durable_pragmas,
                                              NULL, NULL, NULL);
            if (profile->pragmas_rc != SQLITE_OK) {
                capture_sqlite_error(errors, HSB_ERROR_PRIMARY, *connection,
                                     profile->pragmas_rc);
                profile->first_failure_stage = HSB_DURABLE_OPEN_PRAGMA_FAILURE;
                profile->first_failure_rc = profile->pragmas_rc;
            } else profile->configuration_calls_succeeded = 1;
        }
    }
    uint64_t acknowledgement = E_UNKNOWN;
    if (profile->configuration_calls_succeeded) {
        if (sqlite3_get_autocommit(*connection) != 0) acknowledgement = E_OPENED;
    } else {
        if (*connection != NULL) {
            *cleanup_rc = sqlite3_close(*connection);
            if (*cleanup_rc != SQLITE_OK)
                capture_sqlite_error(errors, HSB_ERROR_CLEANUP, *connection, *cleanup_rc);
            if (*cleanup_rc == SQLITE_OK) *connection = NULL;
        }
        if (*connection == NULL) acknowledgement = E_OPEN_FAILED;
    }
    profile->status = HSB_DURABLE_OPEN_CALLS_RETURNED;
    return acknowledgement;
}
