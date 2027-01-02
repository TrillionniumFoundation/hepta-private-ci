/* Deterministic foreign fault facts, NOT SQLite execution/qualification.
 * Root tests still link the actual native HIA policy, never a policy mock.
 */
#include "fake_sqlite_for_bridge.h"
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "fake-provider failure %d: %s\n", __LINE__, #x); abort(); } } while (0)
struct sqlite3 { int autocommit, statements, error_code; const char *error_message; };
struct sqlite3_stmt { sqlite3 *database; };
struct sqlite3_value { int type, bytes; sqlite3_int64 integer; const unsigned char *text; };
fake_sqlite_control fake_sqlite;
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition = PTHREAD_COND_INITIALIZER;
static int blocked, released;
void fake_sqlite_reset(void) {
    memset(&fake_sqlite, 0, sizeof(fake_sqlite));
    fake_sqlite.open_nonnull = 1;
    fake_sqlite.pragma_auto = 1;
    fake_sqlite.prepare_nonnull = 1;
    fake_sqlite.prepare_tail_complete = 1;
    fake_sqlite.step_rc = SQLITE_DONE;
    fake_sqlite.finalize_auto = -1;
    fake_sqlite.commit_auto = 1;
    fake_sqlite.rollback_auto = 1;
    CHECK(pthread_mutex_lock(&gate) == 0);
    blocked = released = 0;
    CHECK(pthread_mutex_unlock(&gate) == 0);
}
static void wait_if(int required) {
    if (!required) return;
    CHECK(pthread_mutex_lock(&gate) == 0);
    blocked = 1;
    CHECK(pthread_cond_broadcast(&condition) == 0);
    while (!released) CHECK(pthread_cond_wait(&condition, &gate) == 0);
    CHECK(pthread_mutex_unlock(&gate) == 0);
}
void fake_sqlite_wait_blocked(void) {
    CHECK(pthread_mutex_lock(&gate) == 0);
    while (!blocked) CHECK(pthread_cond_wait(&condition, &gate) == 0);
    CHECK(pthread_mutex_unlock(&gate) == 0);
}
void fake_sqlite_release(void) {
    CHECK(pthread_mutex_lock(&gate) == 0);
    released = 1;
    CHECK(pthread_cond_broadcast(&condition) == 0);
    CHECK(pthread_mutex_unlock(&gate) == 0);
}
static int observe_return(sqlite3 *database, int returned, int cleanup) {
    CHECK(database != NULL);
    if (returned == SQLITE_OK || returned == SQLITE_ROW || returned == SQLITE_DONE) {
        database->error_code = 0;
        database->error_message = "not an error";
    } else if (cleanup) {
        database->error_code = fake_sqlite.cleanup_error_code_override ? fake_sqlite.cleanup_extended_code : returned;
        database->error_message = fake_sqlite.cleanup_error_message != NULL ? fake_sqlite.cleanup_error_message : "cleanup error";
    } else {
        database->error_code = fake_sqlite.error_code_override ? fake_sqlite.error_extended_code : returned;
        database->error_message = fake_sqlite.error_message != NULL ? fake_sqlite.error_message : "primary error";
    }
    return returned;
}
int sqlite3_open_v2(const char *filename, sqlite3 **out, int flags, const char *vfs) {
    CHECK(filename != NULL && filename[0] == '/' && out != NULL && vfs == NULL);
    CHECK(flags == (fake_sqlite.expected_durable_profile
        ? (SQLITE_OPEN_URI | SQLITE_OPEN_NOMUTEX | SQLITE_OPEN_PRIVATECACHE | SQLITE_OPEN_READWRITE)
        : (SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX)));
    if (fake_sqlite.expected_durable_profile)
        fake_sqlite.profile_open_at = ++fake_sqlite.profile_clock;
    fake_sqlite.opens++;
    *out = NULL;
    if (fake_sqlite.open_nonnull) {
        *out = calloc(1, sizeof(**out)); CHECK(*out != NULL); (*out)->autocommit = 1;
    }
    return *out == NULL ? fake_sqlite.open_rc : observe_return(*out, fake_sqlite.open_rc, 0);
}
int sqlite3_extended_result_codes(sqlite3 *database, int enabled) {
    CHECK(database != NULL && enabled == 1 && fake_sqlite.expected_durable_profile);
    fake_sqlite.extended_codes_calls++;
    fake_sqlite.profile_extended_at = ++fake_sqlite.profile_clock;
    return observe_return(database, fake_sqlite.extended_codes_rc, 0);
}
int sqlite3_busy_timeout(sqlite3 *database, int milliseconds) {
    CHECK(database != NULL && fake_sqlite.expected_durable_profile);
    fake_sqlite.busy_timeout_calls++; fake_sqlite.observed_busy_ms = milliseconds;
    fake_sqlite.profile_busy_at = ++fake_sqlite.profile_clock;
    wait_if(fake_sqlite.block_busy_timeout);
    return observe_return(database, fake_sqlite.busy_timeout_rc, 0);
}
int sqlite3_exec(sqlite3 *database, const char *sql,
                 int (*callback)(void *, int, char **, char **), void *context, char **error) {
    CHECK(database != NULL && sql != NULL && callback == NULL && context == NULL && error == NULL);
    if (strcmp(sql, "PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON; "
                    "PRAGMA synchronous = FULL; PRAGMA recursive_triggers = ON; ") == 0) {
        CHECK(fake_sqlite.expected_durable_profile);
        fake_sqlite.pragma_calls++;
        fake_sqlite.profile_pragma_at = ++fake_sqlite.profile_clock;
        wait_if(fake_sqlite.block_pragmas);
        database->autocommit = fake_sqlite.pragma_auto;
        return observe_return(database, fake_sqlite.pragma_rc, 0);
    }
    if (strcmp(sql, "BEGIN IMMEDIATE") == 0) {
        fake_sqlite.begins++; database->autocommit = fake_sqlite.begin_auto; return observe_return(database, fake_sqlite.begin_rc, 0);
    }
    if (strcmp(sql, "COMMIT") == 0) {
        fake_sqlite.commits++; database->autocommit = fake_sqlite.commit_auto;
        wait_if(fake_sqlite.block_commit); return observe_return(database, fake_sqlite.commit_rc, 0);
    }
    CHECK(strcmp(sql, "ROLLBACK") == 0);
    fake_sqlite.rollbacks++; database->autocommit = fake_sqlite.rollback_auto; return observe_return(database, fake_sqlite.rollback_rc, 0);
}
int sqlite3_prepare_v2(sqlite3 *database, const char *sql, int bytes,
                       sqlite3_stmt **statement, const char **tail) {
    CHECK(database != NULL && sql != NULL && statement != NULL && tail != NULL);
    CHECK(bytes > 0 && (size_t)bytes == strlen(sql) + 1);
    fake_sqlite.prepares++; database->autocommit = fake_sqlite.prepare_auto; *statement = NULL;
    if (fake_sqlite.prepare_nonnull) {
        *statement = malloc(sizeof(**statement)); CHECK(*statement != NULL);
        (*statement)->database = database; database->statements++;
    }
    *tail = fake_sqlite.prepare_tail_complete ? sql + bytes - 1 : sql;
    return observe_return(database, fake_sqlite.prepare_rc, 0);
}
int sqlite3_step(sqlite3_stmt *statement) {
    CHECK(statement != NULL && statement->database != NULL);
    fake_sqlite.steps++; statement->database->autocommit = fake_sqlite.step_auto;
    wait_if(fake_sqlite.block_step); return observe_return(statement->database, fake_sqlite.step_rc, 0);
}
int sqlite3_finalize(sqlite3_stmt *statement) {
    CHECK(statement != NULL && statement->database != NULL);
    fake_sqlite.finalizes++; CHECK(statement->database->statements > 0);
    statement->database->statements--;
    if (fake_sqlite.finalize_auto >= 0) statement->database->autocommit = fake_sqlite.finalize_auto;
    int returned = observe_return(statement->database, fake_sqlite.finalize_rc, 1);
    free(statement); return returned;
}
int sqlite3_close(sqlite3 *database) {
    CHECK(database != NULL); fake_sqlite.closes++;
    if (fake_sqlite.expected_durable_profile)
        fake_sqlite.profile_close_at = ++fake_sqlite.profile_clock;
    if (database->statements != 0) return observe_return(database, SQLITE_BUSY, 1);
    int returned = observe_return(database, fake_sqlite.close_rc, 1);
    if (returned == SQLITE_OK) free(database);
    return returned;
}
int sqlite3_get_autocommit(sqlite3 *database) {
    CHECK(database != NULL);
    if (fake_sqlite.expected_durable_profile)
        fake_sqlite.profile_autocommit_at = ++fake_sqlite.profile_clock;
    if (fake_sqlite.metadata_track)
        fake_sqlite.metadata_autocommit_at = ++fake_sqlite.metadata_clock;
    return database->autocommit;
}
sqlite3_int64 sqlite3_last_insert_rowid(sqlite3 *database) {
    CHECK(database != NULL);
    fake_sqlite.metadata_rowid_reads++;
    if (fake_sqlite.metadata_track)
        fake_sqlite.metadata_rowid_at = ++fake_sqlite.metadata_clock;
    return (sqlite3_int64)fake_sqlite.metadata_rowid;
}
int sqlite3_changes(sqlite3 *database) {
    CHECK(database != NULL);
    fake_sqlite.metadata_changes_reads++;
    if (fake_sqlite.metadata_track)
        fake_sqlite.metadata_changes_at = ++fake_sqlite.metadata_clock;
    return fake_sqlite.metadata_changes;
}
int sqlite3_extended_errcode(sqlite3 *database) {
    CHECK(database != NULL); fake_sqlite.error_code_reads++;
    if (fake_sqlite.expected_durable_profile)
        fake_sqlite.profile_error_code_at = ++fake_sqlite.profile_clock;
    return database->error_code;
}
const char *sqlite3_errmsg(sqlite3 *database) {
    CHECK(database != NULL); fake_sqlite.error_message_reads++;
    if (fake_sqlite.expected_durable_profile)
        fake_sqlite.profile_error_message_at = ++fake_sqlite.profile_clock;
    return database->error_message;
}

/* Additional deterministic data-interface facts. These do not replace HIA. */
int sqlite3_bind_parameter_count(sqlite3_stmt *statement) {
    CHECK(statement != NULL); return fake_sqlite.parameter_count;
}
int sqlite3_column_count(sqlite3_stmt *statement) {
    CHECK(statement != NULL); return fake_sqlite.column_count;
}
static int bind_status(sqlite3_stmt *statement, int index) {
    CHECK(statement != NULL && index >= 1 && index <= 13);
    fake_sqlite.bind_calls++;
    statement->database->autocommit = fake_sqlite.bind_auto;
    wait_if(fake_sqlite.block_bind_index == index);
    return observe_return(statement->database, fake_sqlite.bind_fail_index == index ? fake_sqlite.bind_rc : SQLITE_OK, 0);
}
int sqlite3_bind_int64(sqlite3_stmt *statement, int index, sqlite3_int64 value) {
    CHECK(index >= 1 && index <= 13);
    fake_sqlite.bound_kinds[index - 1] = SQLITE_INTEGER;
    fake_sqlite.bound_integers[index - 1] = value;
    return bind_status(statement, index);
}
int sqlite3_bind_text64(sqlite3_stmt *statement, int index, const char *text,
                        sqlite3_uint64 bytes, void (*destroy)(void *), unsigned char encoding) {
    CHECK(index >= 1 && index <= 13 && text != NULL && bytes <= 256);
    CHECK(destroy == SQLITE_TRANSIENT && encoding == SQLITE_UTF8);
    fake_sqlite.bound_kinds[index - 1] = SQLITE_TEXT;
    fake_sqlite.bound_text_bytes[index - 1] = bytes;
    if (bytes != 0) memcpy(fake_sqlite.bound_text[index - 1], text, (size_t)bytes);
    return bind_status(statement, index);
}
sqlite3_value *sqlite3_column_value(sqlite3_stmt *statement, int index) {
    static sqlite3_value borrowed[12];
    CHECK(statement != NULL && index >= 0 && index < fake_sqlite.column_count && index < 12);
    borrowed[index].type = fake_sqlite.column_types[index];
    borrowed[index].integer = fake_sqlite.column_integers[index];
    borrowed[index].bytes = fake_sqlite.column_bytes[index];
    borrowed[index].text = fake_sqlite.column_text[index];
    return &borrowed[index];
}
sqlite3_value *sqlite3_value_dup(const sqlite3_value *value) {
    CHECK(value != NULL);
    fake_sqlite.value_dup_calls++;
    if (fake_sqlite.value_dup_calls == fake_sqlite.value_dup_fail_call) return NULL;
    sqlite3_value *copy = malloc(sizeof(*copy)); CHECK(copy != NULL); *copy = *value; return copy;
}
void sqlite3_value_free(sqlite3_value *value) {
    CHECK(value != NULL); fake_sqlite.value_free_calls++; free(value);
}
int sqlite3_value_type(sqlite3_value *value) { CHECK(value != NULL); return value->type; }
sqlite3_int64 sqlite3_value_int64(sqlite3_value *value) {
    CHECK(value != NULL); return value->type == SQLITE_NULL ? 0 : value->integer;
}
int sqlite3_value_bytes(sqlite3_value *value) { CHECK(value != NULL); return value->bytes; }
const void *sqlite3_value_blob(sqlite3_value *value) {
    CHECK(value != NULL); return value->bytes == 0 ? NULL : value->text;
}
