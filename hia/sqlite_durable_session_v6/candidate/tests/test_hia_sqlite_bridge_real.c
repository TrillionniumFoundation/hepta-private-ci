/* Root-only actual SQLite + actual linked HIA policy test. Never opens a user
 * database: argv[1] must be a new absolute path created by O_EXCL in this test.
 */
#include "hia_sqlite_bridge.h"
#include <errno.h>
#include <fcntl.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "check failed line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static const unsigned char insert7[] = "INSERT INTO hsb_fixture(value) VALUES(7)";
static const unsigned char insert8[] = "INSERT INTO hsb_fixture(value) VALUES(8)";
static const unsigned char rollback7[] = "INSERT OR ROLLBACK INTO hsb_fixture(value) VALUES(7)";
static const unsigned char select_values[] = "SELECT value FROM hsb_fixture";
static const hsb_registered_statement statements[] = {
    {1, insert7, sizeof(insert7) - 1}, {2, insert8, sizeof(insert8) - 1},
    {3, rollback7, sizeof(rollback7) - 1}, {4, select_values, sizeof(select_values) - 1}
};
static hia_sqlite_bridge *create(const char *filename) {
    hia_sqlite_bridge *bridge = NULL;
    CHECK(hsb_create(41, 73, (const unsigned char *)filename, strlen(filename),
        statements, sizeof(statements) / sizeof(statements[0]), &bridge) == HSB_OK);
    CHECK(bridge != NULL);
    return bridge;
}
static hsb_result call(hia_sqlite_bridge *bridge, enum hia_sqlite_bridge_call event,
                        uint32_t statement) {
    hsb_result snapshot, result;
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected expected = hsb_expected_from_result(&snapshot);
    CHECK(hsb_call(bridge, event, statement, &expected, &result) == HSB_OK);
    CHECK(result.semantic_code == 0 && result.physical_slots_known);
    return result;
}
static int value_count(void *context, int count, char **values, char **names) {
    (void)names;
    CHECK(count == 1 && values[0] != NULL);
    *(int *)context = atoi(values[0]);
    return 0;
}
static void expect_count(const char *filename, int expected) {
    sqlite3 *db = NULL;
    CHECK(sqlite3_open_v2(filename, &db, SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX, NULL) == SQLITE_OK);
    int observed = -1;
    CHECK(sqlite3_exec(db, "SELECT COUNT(*) FROM hsb_fixture", value_count, &observed, NULL) == SQLITE_OK);
    CHECK(observed == expected);
    CHECK(sqlite3_close(db) == SQLITE_OK);
}
static void finish(hia_sqlite_bridge *bridge) {
    hsb_result result = call(bridge, HSB_CLOSE, 0);
    CHECK(result.sqlite_rc == SQLITE_OK && result.acknowledgement_event == 24);
    CHECK(!result.connection_slot_live && !result.statement_slot_live);
    CHECK(hsb_destroy(bridge) == HSB_OK);
}

int main(int argc, char **argv) {
    CHECK(argc == 2 && argv[1][0] == '/');
    int fd = open(argv[1], O_WRONLY | O_CREAT | O_EXCL, 0600);
    CHECK(fd >= 0);
    CHECK(close(fd) == 0);
    sqlite3 *setup = NULL;
    CHECK(sqlite3_open_v2(argv[1], &setup, SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX, NULL) == SQLITE_OK);
    CHECK(sqlite3_exec(setup, "CREATE TABLE hsb_fixture(value INTEGER UNIQUE NOT NULL)", NULL, NULL, NULL) == SQLITE_OK);
    CHECK(sqlite3_close(setup) == SQLITE_OK);

    size_t missing_bytes = strlen(argv[1]) + sizeof(".missing");
    char *missing = malloc(missing_bytes);
    CHECK(missing != NULL);
    CHECK(snprintf(missing, missing_bytes, "%s.missing", argv[1]) > 0);
    CHECK(access(missing, F_OK) != 0 && errno == ENOENT);
    hia_sqlite_bridge *failed_open = create(missing);
    hsb_result failed = call(failed_open, HSB_OPEN, 0);
    CHECK((failed.sqlite_rc & 255) == SQLITE_CANTOPEN && failed.acknowledgement_event == 3);
    CHECK(failed.cleanup_sqlite_rc == SQLITE_OK && !failed.connection_slot_live);
    CHECK(hsb_destroy(failed_open) == HSB_OK);
    CHECK(access(missing, F_OK) != 0 && errno == ENOENT); /* OPEN never creates. */
    free(missing);

    /* A second connection exists only inside this isolated new fixture to
     * force actual BEGIN IMMEDIATE contention; it performs no business write.
     */
    sqlite3 *blocker = NULL;
    CHECK(sqlite3_open_v2(argv[1], &blocker, SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX, NULL) == SQLITE_OK);
    CHECK(sqlite3_exec(blocker, "BEGIN IMMEDIATE", NULL, NULL, NULL) == SQLITE_OK);
    hia_sqlite_bridge *contended = create(argv[1]);
    call(contended, HSB_OPEN, 0);
    hsb_result blocked = call(contended, HSB_BEGIN, 0);
    CHECK((blocked.sqlite_rc & 255) == SQLITE_BUSY && blocked.acknowledgement_event == 6);
    CHECK(blocked.state[7] == 0 && blocked.state[14] == 0);
    CHECK(sqlite3_exec(blocker, "ROLLBACK", NULL, NULL, NULL) == SQLITE_OK);
    CHECK(sqlite3_close(blocker) == SQLITE_OK);
    CHECK(call(contended, HSB_BEGIN, 0).acknowledgement_event == 5);
    call(contended, HSB_ROLLBACK, 0);
    finish(contended);

    hia_sqlite_bridge *bridge = create(argv[1]);
    hsb_result snapshot, refused;
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected wrong = hsb_expected_from_result(&snapshot);
    wrong.owner++;
    CHECK(hsb_call(bridge, HSB_OPEN, 0, &wrong, &refused) == HSB_POLICY_REFUSED);
    CHECK(refused.semantic_code == 1 && refused.sqlite_rc == -1);
    CHECK(memcmp(refused.state, snapshot.state, sizeof(snapshot.state)) == 0);

    CHECK(call(bridge, HSB_OPEN, 0).acknowledgement_event == 2);
    CHECK(call(bridge, HSB_BEGIN, 0).acknowledgement_event == 5);
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    wrong = hsb_expected_from_result(&snapshot);
    wrong.revision--;
    CHECK(hsb_call(bridge, HSB_PREPARE, 1, &wrong, &refused) == HSB_POLICY_REFUSED);
    CHECK(refused.semantic_code == 3 && refused.sqlite_rc == -1 && !refused.statement_slot_live);
    CHECK(call(bridge, HSB_PREPARE, 1).acknowledgement_event == 8);
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected live_statement = hsb_expected_from_result(&snapshot);
    CHECK(hsb_call(bridge, HSB_CLOSE, 0, &live_statement, &refused) == HSB_POLICY_REFUSED);
    CHECK(refused.semantic_code == 8 && refused.sqlite_rc == -1 && refused.statement_slot_live);
    hsb_result result = call(bridge, HSB_STEP, 0);
    CHECK(result.sqlite_rc == SQLITE_DONE && result.acknowledgement_event == 12);
    CHECK(call(bridge, HSB_FINALIZE, 0).acknowledgement_event == 15);
    result = call(bridge, HSB_COMMIT, 0);
    CHECK(result.sqlite_rc == SQLITE_OK && result.acknowledgement_event == 18 && result.state[15] == 1);
    finish(bridge);
    expect_count(argv[1], 1); /* Actual reopen observes the committed write. */

    bridge = create(argv[1]);
    call(bridge, HSB_OPEN, 0);
    call(bridge, HSB_BEGIN, 0);
    call(bridge, HSB_PREPARE, 2);
    CHECK(call(bridge, HSB_STEP, 0).sqlite_rc == SQLITE_DONE);
    call(bridge, HSB_FINALIZE, 0);
    CHECK(hsb_snapshot(bridge, &snapshot) == HSB_OK);
    hsb_expected expected = hsb_expected_from_result(&snapshot);
    CHECK(hsb_cancel(bridge, &expected, &result) == HSB_OK && result.state[13] == 1);
    expected = hsb_expected_from_result(&result);
    CHECK(hsb_call(bridge, HSB_COMMIT, 0, &expected, &refused) == HSB_POLICY_REFUSED);
    CHECK(refused.sqlite_rc == -1 && refused.semantic_code == 8);
    CHECK(call(bridge, HSB_ROLLBACK, 0).acknowledgement_event == 22);
    finish(bridge);
    expect_count(argv[1], 1); /* Cancel did not authorize commit or hide rollback. */

    bridge = create(argv[1]);
    call(bridge, HSB_OPEN, 0);
    call(bridge, HSB_BEGIN, 0);
    call(bridge, HSB_PREPARE, 1); /* Duplicate UNIQUE value, ordinary ABORT. */
    result = call(bridge, HSB_STEP, 0);
    CHECK((result.sqlite_rc & 255) == SQLITE_CONSTRAINT && result.acknowledgement_event == 13);
    CHECK(result.state[7] == 2 && result.state[10] == 7);
    result = call(bridge, HSB_FINALIZE, 0);
    CHECK((result.sqlite_rc & 255) == SQLITE_CONSTRAINT && result.acknowledgement_event == 15);
    CHECK(!result.statement_slot_live && result.state[7] == 2);
    call(bridge, HSB_ROLLBACK, 0);
    finish(bridge);
    expect_count(argv[1], 1);

    bridge = create(argv[1]);
    call(bridge, HSB_OPEN, 0);
    call(bridge, HSB_BEGIN, 0);
    call(bridge, HSB_PREPARE, 4);
    result = call(bridge, HSB_STEP, 0);
    CHECK(result.sqlite_rc == SQLITE_ROW && result.acknowledgement_event == 11);
    result = call(bridge, HSB_STEP, 0);
    CHECK(result.sqlite_rc == SQLITE_DONE && result.acknowledgement_event == 12);
    call(bridge, HSB_FINALIZE, 0);
    call(bridge, HSB_ROLLBACK, 0);
    finish(bridge);

    bridge = create(argv[1]);
    call(bridge, HSB_OPEN, 0);
    call(bridge, HSB_BEGIN, 0);
    call(bridge, HSB_PREPARE, 3); /* Actual SQLite automatic transaction rollback. */
    result = call(bridge, HSB_STEP, 0);
    CHECK((result.sqlite_rc & 255) == SQLITE_CONSTRAINT && result.acknowledgement_event == 25);
    CHECK(result.state[5] == 4 && result.state[7] == 5 && result.state[10] == 8);
    expected = hsb_expected_from_result(&result);
    CHECK(hsb_dispose_quarantine(bridge, &expected, &result) == HSB_OK);
    CHECK(result.acknowledgement_event == 26 && !result.connection_slot_live && !result.statement_slot_live);
    CHECK(result.state[5] == 0 && result.state[7] == 5); /* Disposal is not business readback. */
    CHECK(hsb_destroy(bridge) == HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    expected = hsb_expected_from_result(&result);
    CHECK(hsb_call(bridge, HSB_OPEN, 0, &expected, &refused) == HSB_POLICY_REFUSED);
    CHECK(refused.semantic_code == 8 && refused.sqlite_rc == -1);
    expect_count(argv[1], 1);
    /* The unresolved owner record is intentionally retained until process exit.
     * No readback proof is fabricated merely to free that logical obligation.
     */
    puts("ACTUAL_SQLITE_AND_ACTUAL_HIA_POLICY_FIXTURE_ONLY_OK");
    return 0;
}
