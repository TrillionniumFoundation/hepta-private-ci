#define _GNU_SOURCE
#include "sqlite_owned_v7.h"
#include "sqlite3.h"
#include <fcntl.h>
#include <stdatomic.h>
#include <sys/stat.h>

/* Keep the original SQL helpers and fourteen controls in their own input. */
#define main original_resource_controls_main
#define __wrap_sqlite3_exec original_wrapped_exec
#include "resource_controls-v3.c"
#undef __wrap_sqlite3_exec
#undef main

static atomic_int permission = ATOMIC_VAR_INIT(1);
static int fence_before_commit, replace_after_commit;
static const char replacement[] = "foreign namespace replacement must remain";
static int read_permission(void *context) {
    CHECK(context == &permission);
    return atomic_load_explicit(&permission, memory_order_seq_cst);
}
static int fence_permission(void *context) {
    CHECK(context == &permission);
    atomic_store_explicit(&permission, 0, memory_order_seq_cst);
    return 1;
}
static char *named(const char *suffix) {
    size_t bytes = strlen(database) + strlen(suffix) + 1;
    char *name = malloc(bytes); CHECK(name != NULL);
    CHECK(snprintf(name, bytes, "%s%s", database, suffix) == (int)bytes - 1);
    return name;
}
static void replace_file(const char *suffix) {
    char *name = named(suffix);
    char *saved = malloc(strlen(name) + 7); CHECK(saved != NULL);
    sprintf(saved, "%s.saved", name);
    CHECK(rename(name, saved) == 0);
    int fd = open(name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    CHECK(fd >= 0 && write(fd, replacement, sizeof(replacement)) == (ssize_t)sizeof(replacement));
    CHECK(fsync(fd) == 0 && close(fd) == 0);
    free(name); free(saved);
}
static void assert_replacement_and_restore_after_close(const char *suffix) {
    char *name = named(suffix);
    int fd = open(name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC); CHECK(fd >= 0);
    unsigned char data[sizeof(replacement) + 1];
    CHECK(read(fd, data, sizeof(data)) == (ssize_t)sizeof(replacement));
    CHECK(!memcmp(data, replacement, sizeof(replacement)) && close(fd) == 0);
    char *saved = malloc(strlen(name) + 9), *foreign = malloc(strlen(name) + 9);
    CHECK(saved != NULL && foreign != NULL);
    sprintf(saved, "%s.saved", name); sprintf(foreign, "%s.foreign", name);
    /* Fixture-only restoration follows the observed SQLite physical close.
     * Production never repairs a changed namespace by filename. */
    CHECK(rename(name, foreign) == 0 && rename(saved, name) == 0);
    free(name); free(saved); free(foreign);
}
int __wrap_sqlite3_exec(sqlite3 *db, const char *sql,
                        int (*callback)(void *, int, char **, char **),
                        void *context, char **error) {
    if (fence_before_commit && !strcmp(sql, "COMMIT")) {
        fence_before_commit = 0;
        atomic_store_explicit(&permission, 0, memory_order_seq_cst);
    }
    int rc = original_wrapped_exec(db, sql, callback, context, error);
    if (replace_after_commit && !strcmp(sql, "COMMIT") && rc == SQLITE_OK) {
        replace_after_commit = 0;
        replace_file("-wal");
    }
    return rc;
}
static hso7_file_result file_result(hso7_effect *effect) {
    hso7_file_result result;
    CHECK(hso7_effect_files(effect, &result) == HSO7_OK);
    CHECK(result.bound == 1);
    return result;
}
static void actual_fixture(void) {
    fixture(0);
    sqlite3 *db = connect();
    exec(db, "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL");
    CHECK(sqlite3_close(db) == SQLITE_OK && chmod(database, 0600) == 0);
}
static void create_bound(void) {
    char *parent_name = strdup(database); CHECK(parent_name != NULL);
    char *slash = strrchr(parent_name, '/'); CHECK(slash != NULL && slash != parent_name);
    *slash = 0;
    int parent = open(parent_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    int main_file = open(database, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    CHECK(parent >= 0 && main_file >= 0);
    int sidecars[2];
    for (unsigned i = 0; i < 2; ++i) {
        char *name = named(i == 0 ? "-wal" : "-shm");
        sidecars[i] = open(name, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
        CHECK(sidecars[i] >= 0 || errno == ENOENT);
        free(name);
    }
    hso7_files *files = NULL;
    CHECK(hso7_files_bind((const unsigned char *)database, strlen(database), parent,
                         main_file, sidecars[0], sidecars[1], &files) == SQLITE_OK);
    uint64_t owner[2] = {11, 12}, identity[2] = {21, 22};
    CHECK(hso7_create_bound_guarded((const unsigned char *)database, strlen(database),
        owner, identity, files, &permission, read_permission, fence_permission, &session) == HSO7_OK);
    /* All borrowed descriptions close before SQLite acquires any lock. */
    for (unsigned i = 0; i < 2; ++i) if (sidecars[i] >= 0) CHECK(close(sidecars[i]) == 0);
    CHECK(close(main_file) == 0 && close(parent) == 0);
    free(parent_name);
}
static void open_bound(void) {
    create_bound();
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int rc = hso7_open(session, &e, &effect);
    hso7_snapshot s = remember(effect, rc, HSO7_OK);
    CHECK(s.sqlite_rc == SQLITE_OK && s.connection_live && s.policy_initialized);
    hso7_file_result files = file_result(effect);
    CHECK(files.scope_started && files.before_status == SQLITE_OK && files.after_status == SQLITE_OK);
    CHECK(files.persist_rc == SQLITE_OK && files.persist_value == 1);
    CHECK((files.after.sqlite_present & 2) != 0 && !files.after.poisoned);
    CHECK(hso7_cancel_create(&cancel) == HSO7_OK);
}
static hso7_snapshot bound_finish(uint64_t kind, uint64_t code, int status) {
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int rc = hso7_finish(session, &e, kind, code, &effect);
    return remember(effect, rc, status);
}
static hso7_snapshot bound_close(int status) {
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int rc = hso7_close(session, &e, &effect);
    return remember(effect, rc, status);
}
static hso7_snapshot bound_ack(int status) {
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int rc = hso7_acknowledge(session, &e, &effect);
    return remember(effect, rc, status);
}
static void bound_success(void) {
    actual_fixture(); open_bound();
    CHECK(begin(1, HSO7_OK).transaction_active);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    hso7_snapshot s = bound_finish(0, 0, HSO7_OK);
    assert_result(s, 1, 0);
    hso7_file_result files = file_result(held[held_count - 1]);
    CHECK(files.before_status == SQLITE_OK && files.after_status == SQLITE_OK);
    CHECK(files.after.present == 15 && files.after.sqlite_present == 14 && !files.after.poisoned);
    CHECK(begin(2, HSO7_DENIED).policy[18] == 0);
    CHECK(!bound_close(HSO7_OK).connection_live);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    CHECK(bound_ack(HSO7_OK).policy[18] == 1);
    CHECK(hso7_destroy(session) == HSO7_OK); session = NULL;
    CHECK(rows() == 1);
}
static void bound_cancel(void) {
    actual_fixture(); open_bound(); begin(1, HSO7_OK);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    hso7_cancel_request(cancel);
    hso7_snapshot s = bound_finish(0, 0, HSO7_OK);
    assert_result(s, 4, 1);
    CHECK(atomic_load_explicit(&permission, memory_order_seq_cst) == 0);
    CHECK(!bound_close(HSO7_OK).connection_live);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    CHECK(bound_ack(HSO7_OK).policy[18] == 1);
    CHECK(hso7_destroy(session) == HSO7_OK); session = NULL;
    CHECK(rows() == 0);
}
static void bound_main_replaced(void) {
    actual_fixture(); create_bound(); replace_file("");
    hso7_expected e = expected(); hso7_effect *effect = NULL;
    int rc = hso7_open(session, &e, &effect);
    hso7_snapshot s = remember(effect, rc, HSO7_IDENTITY);
    CHECK(!s.entered && !s.connection_live && !s.policy_initialized && s.sqlite_rc == -1);
    CHECK(file_result(effect).before_status == SQLITE_IOERR_FSTAT);
    CHECK(atomic_load_explicit(&permission, memory_order_seq_cst) == 0);
    CHECK(!bound_close(HSO7_IDENTITY).connection_live);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    assert_replacement_and_restore_after_close("");
    CHECK(rows() == 0);
}
static void bound_sidecar_replaced(const char *suffix) {
    actual_fixture(); open_bound(); begin(1, HSO7_OK);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    replace_file(suffix);
    hso7_snapshot denied = bound_finish(0, 0, HSO7_DENIED);
    CHECK(denied.transaction_active && denied.transitions == 0 && denied.host_quarantine);
    CHECK(file_result(held[held_count - 1]).before_status == SQLITE_IOERR_FSTAT);
    CHECK(atomic_load_explicit(&permission, memory_order_seq_cst) == 0);
    hso7_snapshot rolled_back = bound_finish(3, 9988, HSO7_IDENTITY);
    CHECK(!rolled_back.transaction_active && rolled_back.policy[12] == 3 && rolled_back.policy[13] == 9988);
    hso7_transition transition;
    CHECK(rolled_back.transitions == 1 && hso7_effect_transition(held[held_count - 1], 0, &transition) == HSO7_OK);
    CHECK(transition.action == 5 && transition.sqlite_rc == SQLITE_OK);
    CHECK(bound_ack(HSO7_IDENTITY).policy[18] == 1);
    CHECK(!bound_close(HSO7_IDENTITY).connection_live);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    assert_replacement_and_restore_after_close(suffix);
    CHECK(rows() == 0);
}
static void bound_replaced_after_commit(void) {
    actual_fixture(); open_bound(); begin(1, HSO7_OK);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    replace_after_commit = 1;
    hso7_snapshot s = bound_finish(0, 0, HSO7_IDENTITY);
    CHECK(!replace_after_commit);
    assert_result(s, 1, 1);
    CHECK(s.host_quarantine && !s.transaction_active && s.transitions == 1);
    hso7_transition transition;
    CHECK(hso7_effect_transition(held[held_count - 1], 0, &transition) == HSO7_OK);
    CHECK(transition.action == 4 && transition.sqlite_rc == SQLITE_OK);
    CHECK(file_result(held[held_count - 1]).after_status == SQLITE_IOERR_FSTAT);
    CHECK(atomic_load_explicit(&permission, memory_order_seq_cst) == 0);
    CHECK(bound_ack(HSO7_IDENTITY).policy[11] == 1);
    s = bound_close(HSO7_IDENTITY);
    CHECK(!s.connection_live && s.transitions == 1 && s.policy[11] == 1);
    CHECK(hso7_effect_transition(held[held_count - 1], 0, &transition) == HSO7_OK);
    CHECK(transition.action == 6 && transition.sqlite_rc == SQLITE_OK);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    assert_replacement_and_restore_after_close("-wal");
    CHECK(rows() == 1);
}
static void bound_real_commit_fence(void) {
    actual_fixture(); open_bound(); begin(1, HSO7_OK);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    fence_before_commit = 1;
    hso7_snapshot s = bound_finish(0, 0, HSO7_OK);
    CHECK(!fence_before_commit);
    assert_result(s, 5, 1);
    hso7_transition transition;
    CHECK(s.transitions == 1 && hso7_effect_transition(held[held_count - 1], 0, &transition) == HSO7_OK);
    CHECK(transition.action == 4 && transition.sqlite_rc == SQLITE_CONSTRAINT_COMMITHOOK);
    CHECK(file_result(held[held_count - 1]).after_status == SQLITE_OK);
    CHECK(bound_ack(HSO7_OK).policy[18] == 1);
    CHECK(!bound_close(HSO7_OK).connection_live);
    CHECK(hso7_destroy(session) == HSO7_RETAINED);
    CHECK(rows() == 0);
}
int main(int argc, char **argv) {
    CHECK(argc == 4); schema = argv[2]; database = argv[3];
    const uint64_t expected_layout[] = {7, 80, 184, 24, 104, 4, 4, UINT64_MAX};
    for (unsigned i = 0; i < sizeof(expected_layout) / sizeof(expected_layout[0]); ++i)
        CHECK(hso7_files_abi_probe(i) == expected_layout[i]);
    if (!strcmp(argv[1], "bound_success_delivery")) bound_success();
    else if (!strcmp(argv[1], "bound_cancel_close_ack")) bound_cancel();
    else if (!strcmp(argv[1], "bound_main_before_open")) bound_main_replaced();
    else if (!strcmp(argv[1], "bound_wal_during_body")) bound_sidecar_replaced("-wal");
    else if (!strcmp(argv[1], "bound_shm_during_body")) bound_sidecar_replaced("-shm");
    else if (!strcmp(argv[1], "bound_replaced_after_commit")) bound_replaced_after_commit();
    else if (!strcmp(argv[1], "bound_actual_commit_fence")) bound_real_commit_fence();
    else CHECK(0);
    for (size_t i = 0; i < held_count; ++i) hso7_effect_release(held[i]);
    if (cancel != NULL) hso7_cancel_release(cancel);
    printf("{\"case\":\"%s\",\"passed\":true,\"calls\":%u,\"production_owner\":false}\n", argv[1], calls);
    return 0;
}
