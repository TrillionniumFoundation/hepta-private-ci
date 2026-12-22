#include "sqlite_owned_v7.h"
#include "sqlite3.h"
#include <stdatomic.h>
#include <sys/stat.h>

/* Original controls and fault machinery remain byte-identical inputs. */
#define main original_resource_controls_main
#define __wrap_sqlite3_exec original_profile_exec
#include "resource_controls-v3.c"
#undef __wrap_sqlite3_exec
#undef main

static atomic_int allowed = ATOMIC_VAR_INIT(1);
static sqlite3 *actual_database;
static int initialize_delete;
static unsigned journal_queries, synchronous_queries;
static const char *denied_pragma;
static int permit(void *context) {
    CHECK(context == &allowed);
    return atomic_load_explicit(&allowed, memory_order_seq_cst);
}
static int fence(void *context) {
    CHECK(context == &allowed);
    atomic_store_explicit(&allowed, 0, memory_order_seq_cst);
    return 1;
}
int __wrap_sqlite3_exec(sqlite3 *db, const char *sql,
                        int (*callback)(void *, int, char **, char **),
                        void *context, char **error) {
    if (!strncmp(sql, "PRAGMA ", 7)) actual_database = db;
    if (initialize_delete && !strcmp(sql, "PRAGMA journal_mode=WAL")) {
        /* Suppress only the setter. SQLite still executes a real read-only
         * PRAGMA and returns its actual mode; no observed row is fabricated. */
        return __real_sqlite3_exec(db, "PRAGMA journal_mode", callback, context, error);
    }
    return original_profile_exec(db, sql, callback, context, error);
}
static int authorize(void *context, int action, const char *one, const char *two,
                     const char *db, const char *trigger) {
    (void)context; (void)two; (void)db; (void)trigger;
    if (action == SQLITE_PRAGMA && one != NULL) {
        if (!strcmp(one, "journal_mode")) ++journal_queries;
        if (!strcmp(one, "synchronous")) ++synchronous_queries;
        if (denied_pragma != NULL && !strcmp(one, denied_pragma)) return SQLITE_DENY;
    }
    return SQLITE_OK;
}
/* Keep output assignment separate from remember: C argument evaluation order
 * cannot be used to observe the pointer written by the same function call. */
static void open_profile_owner(void) {
    fixture(0);
    /* The actual owned-open provider admits an existing WAL-format database.
     * Prepare and close that original prerequisite before injecting a fault
     * into the later owner's initializer. This connection is not retained. */
    sqlite3 *prepared = connect();
    CHECK(__real_sqlite3_exec(prepared, "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL",
                            NULL, NULL, NULL) == SQLITE_OK);
    CHECK(sqlite3_close(prepared) == SQLITE_OK);
    CHECK(chmod(database, 0600) == 0);
    hso7_files *files = NULL;
    CHECK(hso7_files_open_owned((const unsigned char *)database, strlen(database), &files) == SQLITE_OK);
    if (initialize_delete) {
        /* Fault stimulus before any owner SQLite connection/lock exists:
         * another real, fully closed connection changes the same pinned file.
         * This deliberately violates exclusive profile preparation; the bound
         * owner must read its actual state rather than trust prior settings.
         * Performing this inside the owner would correctly be rejected by
         * its WAL-only namespace provider, before reaching profile readback. */
        sqlite3 *changed = connect();
        CHECK(__real_sqlite3_exec(changed, "PRAGMA journal_mode=DELETE",
                                 NULL, NULL, NULL) == SQLITE_OK);
        CHECK(sqlite3_close(changed) == SQLITE_OK);
    }
    uint64_t owner[2] = {11, 12}, identity[2] = {21, 22};
    CHECK(hso7_create_bound_guarded((const unsigned char *)database, strlen(database),
        owner, identity, files, &allowed, permit, fence, &session) == HSO7_OK);
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int status = hso7_open(session, &e, &effect);
    hso7_snapshot opened = remember(effect, status, HSO7_OK);
    CHECK(opened.sqlite_rc == SQLITE_OK && opened.connection_live && opened.policy_initialized);
    CHECK(actual_database != NULL);
    CHECK(sqlite3_set_authorizer(actual_database, authorize, NULL) == SQLITE_OK);
    CHECK(hso7_cancel_create(&cancel) == HSO7_OK);
}
static hso7_snapshot profile(unsigned field, int wanted, hso7_row **row) {
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int status = hso7_profile_query(session, &e, field, &effect, row);
    hso7_snapshot observed = remember(effect, status, wanted);
    CHECK(observed.operation == HSO7_PROFILE);
    return observed;
}
static void mode_is(hso7_row *row, const char *mode) {
    CHECK(row != NULL && hso7_row_columns(row) == 1);
    hso7_cell cell; CHECK(hso7_row_cell(row, 0, &cell) == HSO7_OK);
    CHECK(cell.storage_class == SQLITE_TEXT && cell.byte_count == strlen(mode));
    CHECK(!memcmp(cell.bytes, mode, cell.byte_count));
}
static void sync_is(hso7_row *row, int64_t mode) {
    hso7_cell cell; CHECK(row != NULL && hso7_row_columns(row) == 1);
    CHECK(hso7_row_cell(row, 0, &cell) == HSO7_OK);
    CHECK(cell.storage_class == SQLITE_INTEGER && cell.integer == mode);
}
static void closed(void) {
    CHECK(sqlite3_set_authorizer(actual_database, NULL, NULL) == SQLITE_OK);
    CHECK(!close_owner().connection_live);
    CHECK(hso7_destroy(session) == HSO7_OK); session = NULL;
}
static void normal_readback(void) {
    open_profile_owner();
    hso7_row *journal = NULL, *sync = NULL;
    hso7_snapshot first = profile(1, HSO7_OK, &journal);
    hso7_snapshot second = profile(2, HSO7_OK, &sync);
    CHECK(first.sqlite_rc == SQLITE_DONE && second.sqlite_rc == SQLITE_DONE);
    CHECK(!first.transaction_active && !second.transaction_active);
    CHECK(first.finalize_rc == SQLITE_OK && second.finalize_rc == SQLITE_OK);
    CHECK(journal_queries == 1 && synchronous_queries == 1);
    mode_is(journal, "wal"); sync_is(sync, 2);
    closed();
    /* Detached raw values remain readable after actual owner destruction. */
    mode_is(journal, "wal"); sync_is(sync, 2);
    hso7_row_release(journal); hso7_row_release(sync);
}
static void non_wal_and_second_query(void) {
    initialize_delete = 1; open_profile_owner();
    hso7_row *journal = NULL, *sync = NULL;
    CHECK(profile(1, HSO7_OK, &journal).sqlite_rc == SQLITE_DONE);
    mode_is(journal, "delete");
    CHECK(profile(2, HSO7_OK, &sync).sqlite_rc == SQLITE_DONE);
    sync_is(sync, 2);
    CHECK(journal_queries == 1 && synchronous_queries == 1);
    hso7_row_release(journal); hso7_row_release(sync); closed();
}
static void changed_synchronous(void) {
    open_profile_owner();
    CHECK(__real_sqlite3_exec(actual_database, "PRAGMA synchronous=OFF", NULL, NULL, NULL) == SQLITE_OK);
    journal_queries = synchronous_queries = 0;
    hso7_row *journal = NULL, *sync = NULL;
    CHECK(profile(1, HSO7_OK, &journal).sqlite_rc == SQLITE_DONE);
    CHECK(profile(2, HSO7_OK, &sync).sqlite_rc == SQLITE_DONE);
    mode_is(journal, "wal"); sync_is(sync, 0);
    CHECK(journal_queries == 1 && synchronous_queries == 1);
    hso7_row_release(journal); hso7_row_release(sync); closed();
}
static void actual_query_failure(int second) {
    initialize_delete = second;
    open_profile_owner();
    denied_pragma = second ? "synchronous" : "journal_mode";
    hso7_row *journal = NULL, *sync = NULL;
    hso7_snapshot first = profile(1, HSO7_OK, &journal);
    hso7_snapshot failure = first;
    if (second) {
        CHECK(first.sqlite_rc == SQLITE_DONE);
        mode_is(journal, "delete");
        failure = profile(2, HSO7_OK, &sync);
    }
    CHECK(failure.sqlite_rc == SQLITE_AUTH && failure.prepare_rc == SQLITE_AUTH);
    CHECK(!failure.transaction_active && !failure.statement_live);
    CHECK(journal_queries == 1 && synchronous_queries == (unsigned)second);
    hso7_error_view error;
    CHECK(hso7_effect_error(held[held_count - 1], HSO7_PRIMARY, &error) == HSO7_OK);
    CHECK(error.capture_status == 1 && error.returned == SQLITE_AUTH && error.extended == SQLITE_AUTH);
    CHECK(error.message_bytes > 0);
    if (!second) CHECK(journal == NULL);
    CHECK(sync == NULL);
    hso7_row_release(journal); closed();
}
static void currentness_and_delivery(void) {
    open_profile_owner();
    hso7_row *row = NULL;
    CHECK(profile(1, HSO7_OK, &row).sqlite_rc == SQLITE_DONE); hso7_row_release(row);
    CHECK(profile(2, HSO7_OK, &row).sqlite_rc == SQLITE_DONE); hso7_row_release(row);
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int status = hso7_begin(session, &e, 1, 1, cancel, &effect);
    hso7_snapshot started = remember(effect, status, HSO7_OK);
    hso7_transition transition;
    CHECK(started.transaction_active && started.transitions == 1);
    CHECK(hso7_effect_transition(effect, 0, &transition) == HSO7_OK && transition.action == 2);
    row = NULL;
    CHECK(profile(1, HSO7_DENIED, &row).entered == 0 && row == NULL);
    hso7_bind binds[] = {{1, (const unsigned char *)"L", 1, 0}, {2, NULL, 0, 4097}};
    e = expected(); effect = NULL;
    status = hso7_prepare(session, &e, 1, binds, 2, &effect);
    CHECK(remember(effect, status, HSO7_OK).sqlite_rc == SQLITE_OK);
    e = expected(); effect = NULL;
    status = hso7_step(session, &e, &effect, &row);
    CHECK(remember(effect, status, HSO7_OK).sqlite_rc == SQLITE_DONE && row == NULL);
    e = expected(); effect = NULL;
    status = hso7_finalize(session, &e, &effect);
    CHECK(remember(effect, status, HSO7_OK).sqlite_rc == SQLITE_OK);
    /* Real empty-chain rejection uses the error settlement, not success. */
    hso7_snapshot rejected = finish(3, 44);
    CHECK(rejected.policy[12] == 3 && rejected.policy[13] == 44 && !rejected.transaction_active);
    CHECK(rejected.transitions == 1);
    CHECK(hso7_effect_transition(held[held_count - 1], 0, &transition) == HSO7_OK);
    CHECK(transition.action == 5 && transition.sqlite_rc == SQLITE_OK);
    CHECK(profile(1, HSO7_DENIED, &row).entered == 0 && row == NULL);
    e = expected(); effect = NULL;
    status = hso7_acknowledge(session, &e, &effect);
    CHECK(remember(effect, status, HSO7_OK).policy[18] == 1);
    CHECK(profile(1, HSO7_OK, &row).sqlite_rc == SQLITE_DONE);
    hso7_row_release(row); closed();
}
int main(int argc, char **argv) {
    CHECK(argc == 4); schema = argv[2]; database = argv[3];
    const uint64_t probe[] = {7, 1, 2, HSO7_PROFILE, 4097, UINT64_MAX};
    for (unsigned i = 0; i < sizeof(probe) / sizeof(probe[0]); ++i)
        CHECK(hso7_profile_abi_probe(i) == probe[i]);
    if (!strcmp(argv[1], "profile_actual_readback")) normal_readback();
    else if (!strcmp(argv[1], "profile_non_wal_is_observed")) non_wal_and_second_query();
    else if (!strcmp(argv[1], "profile_changed_synchronous")) changed_synchronous();
    else if (!strcmp(argv[1], "profile_first_sqlite_error")) actual_query_failure(0);
    else if (!strcmp(argv[1], "profile_second_error_precedes_mode_decision")) actual_query_failure(1);
    else if (!strcmp(argv[1], "profile_currentness_and_ack")) currentness_and_delivery();
    else CHECK(0);
    for (size_t i = 0; i < held_count; ++i) hso7_effect_release(held[i]);
    hso7_cancel_release(cancel);
    printf("{\"case\":\"%s\",\"passed\":true,\"calls\":%u,\"production_owner\":false}\n", argv[1], calls);
    return 0;
}
