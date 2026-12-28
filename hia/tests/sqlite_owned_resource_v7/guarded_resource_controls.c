#include "sqlite_owned_v7.h"
#include "sqlite3.h"
#include <stdatomic.h>

/* Reuse the unchanged fourteen resource controls. Only their creator is
 * adapted here. No qualification wrapper enters the delivered library. */
struct test_gate {
    atomic_int allowed, fence_result, fence_changes_permission;
    atomic_uint reads, fences;
};
static struct test_gate gate = {
    ATOMIC_VAR_INIT(1), ATOMIC_VAR_INIT(1), ATOMIC_VAR_INIT(1),
    ATOMIC_VAR_INIT(0), ATOMIC_VAR_INIT(0)
};
static sqlite3 *hook_database;
static unsigned hook_installs, initialization_pragmas;

static int read_gate(void *context) {
    struct test_gate *value = context;
    atomic_fetch_add_explicit(&value->reads, 1, memory_order_seq_cst);
    return atomic_load_explicit(&value->allowed, memory_order_seq_cst);
}
static int fence_gate(void *context) {
    struct test_gate *value = context;
    atomic_fetch_add_explicit(&value->fences, 1, memory_order_seq_cst);
    if (atomic_load_explicit(&value->fence_changes_permission, memory_order_seq_cst))
        atomic_store_explicit(&value->allowed, 0, memory_order_seq_cst);
    return atomic_load_explicit(&value->fence_result, memory_order_seq_cst);
}
static int create_guarded(const unsigned char *filename, size_t bytes,
                           const uint64_t owner[2], const uint64_t identity[2],
                           hso7_session **output) {
    return hso7_create_guarded(filename, bytes, owner, identity, &gate,
                                read_gate, fence_gate, output);
}

#define hso7_create create_guarded
#define main original_resource_controls_main
#define __wrap_sqlite3_exec original_wrapped_exec
#include "resource_controls-v3.c"
#undef __wrap_sqlite3_exec
#undef main
#undef hso7_create

void *__real_sqlite3_commit_hook(sqlite3 *, int (*)(void *), void *);
void *__wrap_sqlite3_commit_hook(sqlite3 *db, int (*callback)(void *), void *context) {
    CHECK(callback != NULL && context != NULL);
    hook_database = db;
    ++hook_installs;
    return __real_sqlite3_commit_hook(db, callback, context);
}
int __wrap_sqlite3_exec(sqlite3 *db, const char *sql,
                        int (*callback)(void *, int, char **, char **),
                        void *context, char **error) {
    if (!strncmp(sql, "PRAGMA ", 7)) {
        CHECK(hook_installs > 0 && hook_database == db);
        ++initialization_pragmas;
    }
    return original_wrapped_exec(db, sql, callback, context, error);
}

static void *fence_at_barrier(void *unused) {
    (void)unused;
    CHECK(pthread_mutex_lock(&mutex) == 0);
    while (barrier_state != 1) CHECK(pthread_cond_wait(&condition, &mutex) == 0);
    atomic_store_explicit(&gate.allowed, 0, memory_order_seq_cst);
    barrier_state = 2;
    CHECK(pthread_cond_broadcast(&condition) == 0);
    CHECK(pthread_mutex_unlock(&mutex) == 0);
    return NULL;
}
static hso7_snapshot open_guarded_without_acceptance(void) {
    uint64_t owner[2] = {11, 12}, identity[2] = {21, 22};
    CHECK(create_guarded((const unsigned char *)database, strlen(database),
                         owner, identity, &session) == HSO7_OK);
    hso7_expected e = expected();
    hso7_effect *effect = NULL;
    int rc = hso7_open(session, &e, &effect);
    CHECK(effect != NULL && held_count < 128);
    held[held_count++] = effect;
    ++calls;
    hso7_snapshot snapshot;
    CHECK(hso7_effect_read(effect, &snapshot) == HSO7_OK);
    CHECK(snapshot.status == rc);
    return snapshot;
}
static void closed_before_open(void) {
    fixture(0);
    atomic_store_explicit(&gate.allowed, 0, memory_order_seq_cst);
    hso7_snapshot s = open_guarded_without_acceptance();
    CHECK(s.status == HSO7_DENIED && !s.entered && !s.connection_live);
    CHECK(s.open_stage == 0 && hook_installs == 0 && initialization_pragmas == 0);
    CHECK(hso7_destroy(session) == HSO7_OK);
    session = NULL;
    CHECK(rows() == 0);
}
static void closed_before_begin(void) {
    fixture(0);
    open_owner();
    CHECK(hook_installs == 1 && initialization_pragmas == 4);
    atomic_store_explicit(&gate.allowed, 0, memory_order_seq_cst);
    hso7_snapshot s = begin(1, HSO7_DENIED);
    CHECK(!s.entered && !s.transaction_active && s.transitions == 0);
    CHECK(rows() == 0 && atomic_load_explicit(&gate.fences, memory_order_seq_cst) == 0);
    CHECK(!close_owner().connection_live);
    CHECK(hso7_destroy(session) == HSO7_OK);
    session = NULL;
}

static void fence_during_commit(int after) {
    fixture(0);
    open_owner();
    CHECK(begin(1, HSO7_OK).transaction_active);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    commit_barrier = after ? 2 : 1;
    pthread_t thread;
    CHECK(pthread_create(&thread, NULL, fence_at_barrier, NULL) == 0);
    hso7_snapshot s = finish(0, 0);
    CHECK(pthread_join(thread, NULL) == 0);
    commit_barrier = 0;
    CHECK(s.transitions == 1);
    hso7_transition trace;
    CHECK(hso7_effect_transition(held[held_count - 1], 0, &trace) == HSO7_OK);
    CHECK(trace.action == 4);
    fprintf(stderr, "gate commit actual rc=%d expected=%d active=%d\n", trace.sqlite_rc,
            after ? SQLITE_OK : SQLITE_CONSTRAINT_COMMITHOOK, trace.transaction_active_after);
    CHECK(trace.sqlite_rc == (after ? SQLITE_OK : SQLITE_CONSTRAINT_COMMITHOOK));
    assert_result(s, after ? 1 : 5, after ? 0 : 1);
    CHECK(rows() == (after ? 1 : 0));
    CHECK(atomic_load_explicit(&gate.allowed, memory_order_seq_cst) == 0);
    CHECK(after || atomic_load_explicit(&gate.fences, memory_order_seq_cst) > 0);
    CHECK(acknowledge().policy[18] == 1);
    CHECK(!begin(2, HSO7_DENIED).entered);
    CHECK(!close_owner().connection_live);
    CHECK(hso7_destroy(session) == (after ? HSO7_OK : HSO7_RETAINED));
    if (after) session = NULL;
}
static void bad_permission_callback(void) {
    fixture(0);
    atomic_store_explicit(&gate.allowed, 2, memory_order_seq_cst);
    hso7_snapshot s = open_guarded_without_acceptance();
    CHECK(s.status == HSO7_POLICY && !s.entered && !s.connection_live);
    CHECK(s.host_quarantine && atomic_load_explicit(&gate.allowed, memory_order_seq_cst) == 0);
    CHECK(atomic_load_explicit(&gate.fences, memory_order_seq_cst) == 1);
    CHECK(hso7_destroy(session) == HSO7_RETAINED && rows() == 0);
}
static void failed_fence_callback(int dishonest) {
    fixture(0);
    open_owner();
    CHECK(begin(1, HSO7_OK).transaction_active);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    atomic_store_explicit(&gate.fence_changes_permission, 0, memory_order_seq_cst);
    atomic_store_explicit(&gate.fence_result, dishonest ? 1 : 0, memory_order_seq_cst);
    hso7_cancel_request(cancel);
    hso7_expected e = expected();
    hso7_effect *effect = NULL;
    int rc = hso7_finish(session, &e, 0, 0, &effect);
    hso7_snapshot s = remember(effect, rc, HSO7_POLICY);
    CHECK(s.host_quarantine && s.transaction_active && s.transitions == 0);
    CHECK(atomic_load_explicit(&gate.allowed, memory_order_seq_cst) == 1);
    CHECK(atomic_load_explicit(&gate.fences, memory_order_seq_cst) > 0);
    CHECK(hso7_destroy(session) == HSO7_RETAINED && rows() == 0);
}
static void shared_gate_closes_second_session(void) {
    fixture(0);
    open_owner();
    hso7_session *first = session;
    hso7_cancel *first_cancel = cancel;
    open_owner();
    hso7_session *second = session;
    hso7_cancel *second_cancel = cancel;
    session = first;
    cancel = first_cancel;
    CHECK(begin(1, HSO7_OK).transaction_active);
    CHECK(insert_event(0).sqlite_rc == SQLITE_DONE);
    hso7_cancel_request(cancel);
    assert_result(finish(0, 0), 4, 1);
    CHECK(atomic_load_explicit(&gate.allowed, memory_order_seq_cst) == 0);
    acknowledge();
    close_owner();
    CHECK(hso7_destroy(session) == HSO7_OK);
    hso7_cancel_release(cancel);
    session = second;
    cancel = second_cancel;
    CHECK(!begin(2, HSO7_DENIED).entered && rows() == 0);
    close_owner();
    CHECK(hso7_destroy(session) == HSO7_OK);
    session = NULL;
}

int main(int argc, char **argv) {
    CHECK(argc == 4);
    if (strncmp(argv[1], "gate_", 5)) return original_resource_controls_main(argc, argv);
    schema = argv[2];
    database = argv[3];
    CHECK(access(database, F_OK) != 0 && errno == ENOENT);
    const char *name = argv[1];
    if (!strcmp(name, "gate_closed_before_open")) closed_before_open();
    else if (!strcmp(name, "gate_closed_before_begin")) closed_before_begin();
    else if (!strcmp(name, "gate_fence_before_commit")) fence_during_commit(0);
    else if (!strcmp(name, "gate_fence_after_commit")) fence_during_commit(1);
    else if (!strcmp(name, "gate_callback_fault")) bad_permission_callback();
    else if (!strcmp(name, "gate_fence_failure")) failed_fence_callback(0);
    else if (!strcmp(name, "gate_fence_false_confirmation")) failed_fence_callback(1);
    else if (!strcmp(name, "gate_shared_sessions")) shared_gate_closes_second_session();
    else CHECK(0);
    for (size_t i = 0; i < held_count; ++i) hso7_effect_release(held[i]);
    hso7_cancel_release(cancel);
    printf("{\"case\":\"%s\",\"calls\":%u,\"passed\":true,"
           "\"unknown_session_retained_until_process_exit\":%s}\n",
           name, calls, session ? "true" : "false");
    return 0;
}
