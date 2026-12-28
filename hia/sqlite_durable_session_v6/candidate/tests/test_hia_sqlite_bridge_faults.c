/* Root-only fake foreign facts + ACTUAL native HIA state policy.
 * This executable is distinct from the real SQLite integration fixture.
 */
#include "hia_sqlite_bridge.h"
#include "fake_sqlite_for_bridge.h"
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "fault check failed %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static const unsigned char sql[] = "SELECT 1";
static hia_sqlite_bridge *create(void) {
    hsb_registered_statement registered = {1, sql, sizeof(sql) - 1};
    hia_sqlite_bridge *bridge = NULL;
    const unsigned char path[] = "/FAKE_PROVIDER_ONLY/database.sqlite3";
    CHECK(hsb_create(41, 73, path, sizeof(path) - 1, &registered, 1, &bridge) == HSB_OK);
    return bridge;
}
static hsb_result call(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call event) {
    hsb_result snapshot, result;
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected expected = hsb_expected_from_result(&snapshot);
    CHECK(hsb_call(bridge, event, event == HSB_PREPARE ? 1 : 0, &expected, &result) == HSB_OK);
    return result;
}
static hia_sqlite_bridge *active(void) {
    hia_sqlite_bridge *bridge = create();
    CHECK(call(bridge, HSB_OPEN).acknowledgement_event == 2);
    CHECK(call(bridge, HSB_BEGIN).acknowledgement_event == 5);
    return bridge;
}
static void rollback_close(hia_sqlite_bridge *bridge) {
    CHECK(call(bridge, HSB_ROLLBACK).acknowledgement_event == 22);
    CHECK(call(bridge, HSB_CLOSE).acknowledgement_event == 24);
    CHECK(hsb_destroy(bridge) == HSB_OK);
}
static hsb_result dispose(hia_sqlite_bridge *bridge) {
    hsb_result snapshot, result;
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected expected = hsb_expected_from_result(&snapshot);
    CHECK(hsb_dispose_quarantine(bridge, &expected, &result) == HSB_OK);
    CHECK(!result.connection_slot_live && !result.statement_slot_live);
    return result;
}
typedef struct {
    hia_sqlite_bridge *bridge;
    enum hia_sqlite_bridge_call event;
    hsb_result result;
} thread_call;
static void *run_call(void *argument) {
    thread_call *state = argument;
    state->result = call(state->bridge, state->event);
    return NULL;
}
static void cancel_during(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call event,
                           uint64_t expected_ack) {
    thread_call state = {bridge, event, {0}};
    pthread_t thread;
    CHECK(pthread_create(&thread, NULL, run_call, &state) == 0);
    fake_sqlite_wait_blocked();
    hsb_result pending, cancelled, busy;
    CHECK(hsb_snapshot(bridge, &pending) == HSB_OK);
    CHECK(!pending.physical_slots_known && pending.state[14] != 0);
    uint64_t ticket = pending.state[14], revision = pending.state[3];
    hsb_expected expected = hsb_expected_from_result(&pending);
    CHECK(hsb_call(bridge, HSB_CLOSE, 0, &expected, &busy) == HSB_BUSY && busy.sqlite_rc == -1);
    CHECK(hsb_cancel(bridge, &expected, &cancelled) == HSB_OK);
    CHECK(cancelled.state[14] == ticket && cancelled.state[3] == revision + 1 && cancelled.state[13] == 1);
    fake_sqlite_release();
    CHECK(pthread_join(thread, NULL) == 0);
    CHECK(state.result.acknowledgement_event == expected_ack && state.result.state[14] == 0);
    CHECK(state.result.state[3] == revision + 2);
}

int main(void) {
    fake_sqlite_reset();
    fake_sqlite.open_rc = SQLITE_CANTOPEN; fake_sqlite.close_rc = SQLITE_BUSY;
    hia_sqlite_bridge *bridge = create();
    hsb_result result = call(bridge, HSB_OPEN);
    CHECK(result.sqlite_rc == SQLITE_CANTOPEN && result.cleanup_sqlite_rc == SQLITE_BUSY);
    CHECK(result.acknowledgement_event == 25 && result.state[5] == 4 && result.connection_slot_live);
    fake_sqlite.close_rc = SQLITE_OK;
    result = dispose(bridge);
    CHECK(result.state[5] == 0 && result.state[7] == 0 && fake_sqlite.closes == 2);
    CHECK(hsb_destroy(bridge) == HSB_OK);

    fake_sqlite_reset(); bridge = active();
    fake_sqlite.prepare_rc = SQLITE_ERROR; fake_sqlite.finalize_rc = SQLITE_IOERR;
    result = call(bridge, HSB_PREPARE);
    CHECK(result.sqlite_rc == SQLITE_ERROR && result.cleanup_sqlite_rc == SQLITE_IOERR);
    CHECK(result.acknowledgement_event == 9 && result.state[7] == 2 && !result.statement_slot_live);
    CHECK(fake_sqlite.finalizes == 1);
    rollback_close(bridge);

    fake_sqlite_reset(); bridge = active(); fake_sqlite.prepare_tail_complete = 0;
    result = call(bridge, HSB_PREPARE);
    CHECK(result.sqlite_rc == SQLITE_OK && result.acknowledgement_event == 9 && !result.statement_slot_live);
    CHECK(fake_sqlite.finalizes == 1);
    rollback_close(bridge);

    fake_sqlite_reset(); bridge = active(); call(bridge, HSB_PREPARE);
    fake_sqlite.finalize_rc = SQLITE_CONSTRAINT;
    result = call(bridge, HSB_FINALIZE);
    CHECK(result.sqlite_rc == SQLITE_CONSTRAINT && result.acknowledgement_event == 15);
    CHECK(!result.statement_slot_live && result.state[7] == 2 && fake_sqlite.finalizes == 1);
    rollback_close(bridge);

    fake_sqlite_reset(); bridge = active(); call(bridge, HSB_PREPARE);
    fake_sqlite.finalize_rc = SQLITE_IOERR; fake_sqlite.finalize_auto = 1;
    result = call(bridge, HSB_FINALIZE);
    CHECK(result.acknowledgement_event == 25 && !result.statement_slot_live);
    CHECK(result.state[7] == 5 && fake_sqlite.finalizes == 1);
    result = dispose(bridge);
    CHECK(fake_sqlite.finalizes == 1 && result.state[7] == 5);
    CHECK(hsb_destroy(bridge) == HSB_RESOURCES_OR_UNKNOWN_REMAIN);

    fake_sqlite_reset(); bridge = active();
    fake_sqlite.commit_rc = SQLITE_IOERR; fake_sqlite.commit_auto = 1;
    result = call(bridge, HSB_COMMIT);
    CHECK(result.sqlite_rc == SQLITE_IOERR && result.acknowledgement_event == 25 && result.state[7] == 5);
    CHECK(result.state[15] == 0); /* No invented rollback/non-commit result. */
    result = dispose(bridge);
    CHECK(result.state[7] == 5 && hsb_destroy(bridge) == HSB_RESOURCES_OR_UNKNOWN_REMAIN);

    fake_sqlite_reset(); bridge = active();
    fake_sqlite.commit_rc = SQLITE_BUSY; fake_sqlite.commit_auto = 0;
    result = call(bridge, HSB_COMMIT);
    CHECK(result.sqlite_rc == SQLITE_BUSY && result.acknowledgement_event == 19 && result.state[7] == 2);
    rollback_close(bridge);

    fake_sqlite_reset(); bridge = active(); fake_sqlite.block_commit = 1;
    cancel_during(bridge, HSB_COMMIT, 18); /* Committed fact wins over late cancel. */
    CHECK(fake_sqlite.commits == 1 && fake_sqlite.rollbacks == 0);
    CHECK(call(bridge, HSB_CLOSE).acknowledgement_event == 24);
    CHECK(hsb_destroy(bridge) == HSB_OK);

    fake_sqlite_reset(); bridge = active(); call(bridge, HSB_PREPARE);
    fake_sqlite.block_step = 1;
    cancel_during(bridge, HSB_STEP, 12);
    CHECK(fake_sqlite.steps == 1 && fake_sqlite.finalizes == 0);
    call(bridge, HSB_FINALIZE); rollback_close(bridge);
    puts("FAKE_FOREIGN_FACTS_WITH_ACTUAL_HIA_POLICY_ONLY_OK");
    return 0;
}
