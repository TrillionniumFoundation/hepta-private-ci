#define _POSIX_C_SOURCE 200809L
/* Root only: actual locked SQLite, same actual bridge.o and actual HIA.
 * Setup/read-only fixture probes are separate test connections. No handle
 * escapes the bridge and no production writer, schema upgrade or recovery
 * resolver is installed. Rows are synthetic; business hashes are not checked.
 */
#include "hia_sqlite_durable_open.h"
#include <errno.h>
#include <fcntl.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "original_local_lease_outbox_migration.inc"
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"durable-real line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static const char digest_shape[]="0000000000000000000000000000000000000000000000000000000000000000";
static hsb_bind_value text(const char *s) {
    hsb_bind_value v={HSB_BIND_TEXT,{(const unsigned char *)s,strlen(s)},0}; return v;
}
static hsb_bind_value integer(int64_t n) {
    hsb_bind_value v={HSB_BIND_I64,{NULL,0},n}; return v;
}
static hsb_expected expected(hia_sqlite_bridge *b) {
    hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r);
}
static hsb_result call(hia_sqlite_bridge *b,enum hia_sqlite_bridge_call action) {
    hsb_expected e=expected(b); hsb_result r; CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
static hia_sqlite_bridge *created(const char *filename) {
    hia_sqlite_bridge *b=NULL;
    CHECK(hsb_create_reconcile_durable_existing(41,73,(const unsigned char *)filename,strlen(filename),&b)==HSB_OK);
    return b;
}
static hsb_result profile_open(hia_sqlite_bridge *b,hsb_durable_open_result *profile,hsb_error_frame **frame) {
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,profile,frame)==HSB_OK);
    CHECK(profile->version==1 && profile->status==HSB_DURABLE_OPEN_CALLS_RETURNED);
    return r;
}
static void open_ok(hia_sqlite_bridge *b) {
    hsb_durable_open_result profile; hsb_error_frame *frame=NULL;
    hsb_result r=profile_open(b,&profile,&frame);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==2 && r.connection_slot_live);
    CHECK(profile.open_had_handle && profile.extended_codes_called && profile.extended_codes_rc==SQLITE_OK
        && profile.busy_timeout_called && profile.busy_timeout_rc==SQLITE_OK
        && profile.pragmas_called && profile.pragmas_rc==SQLITE_OK
        && profile.configuration_calls_succeeded && profile.first_failure_stage==0);
    CHECK(!(profile.open_flags&SQLITE_OPEN_CREATE) && profile.busy_timeout_ms==5000);
    hsb_error_frame_release(frame);
}
static void prepare_event(hia_sqlite_bridge *b,int64_t sequence,const char *id,const char *occurrence) {
    hsb_bind_value values[13]={text("lease"),integer(sequence),text(id),text(occurrence),
        text("00000000-0000-0000-0000-000000000041"),integer(1),text("fence"),
        text("reconcile_committed"),text("{}"),text(digest_shape),text(digest_shape),
        text(digest_shape),integer(42)};
    hsb_result r; hsb_expected e=expected(b);
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_INSERT_EVENT,values,13,&e,&r)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==8
        && r.bind_sqlite_rc==SQLITE_OK && r.data_status==HSB_DATA_OK);
}
static sqlite3 *fixture_open(const char *filename,int flags) {
    sqlite3 *db=NULL; CHECK(sqlite3_open_v2(filename,&db,flags|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    CHECK(db!=NULL); return db;
}
static void fresh_file(const char *filename) {
    int fd=open(filename,O_WRONLY|O_CREAT|O_EXCL,0600); CHECK(fd>=0 && close(fd)==0);
}
static void read_wal_and_committed_row(const char *filename,int expect_committed) {
    sqlite3 *db=fixture_open(filename,SQLITE_OPEN_READONLY); sqlite3_stmt *statement=NULL;
    CHECK(sqlite3_prepare_v2(db,"PRAGMA journal_mode",-1,&statement,NULL)==SQLITE_OK);
    CHECK(sqlite3_step(statement)==SQLITE_ROW);
    const unsigned char *mode=sqlite3_column_text(statement,0);
    CHECK(mode!=NULL && strcmp((const char *)mode,"wal")==0 && sqlite3_step(statement)==SQLITE_DONE);
    CHECK(sqlite3_finalize(statement)==SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db,"SELECT event_id FROM cognitive_local_events ORDER BY event_sequence",-1,&statement,NULL)==SQLITE_OK);
    int rc=sqlite3_step(statement);
    if (expect_committed) {
        CHECK(rc==SQLITE_ROW);
        const unsigned char *id=sqlite3_column_text(statement,0);
        CHECK(id!=NULL && strcmp((const char *)id,"committed-event")==0 && sqlite3_step(statement)==SQLITE_DONE);
    } else CHECK(rc==SQLITE_DONE);
    CHECK(sqlite3_finalize(statement)==SQLITE_OK && sqlite3_close(db)==SQLITE_OK);
}
static void actual_extended_failure(hia_sqlite_bridge *b,int expected_code) {
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL; hsb_error_frame *frame=NULL;
    CHECK(hsb_step_reconcile_captured(b,&e,&r,&row,&frame)==HSB_OK);
    /* Unlike a plain primary SQLITE_CONSTRAINT, these exact returned extended
     * codes prove the successful setter affected this actual connection. */
    CHECK(r.sqlite_rc==expected_code && r.acknowledgement_event==13 && row==NULL);
    hsb_error_view v; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&v)==HSB_OK);
    CHECK(v.capture_status==HSB_ERROR_CAPTURED && v.sqlite_return_code==expected_code
        && v.sqlite_extended_code==expected_code);
    r=call(b,HSB_FINALIZE); CHECK(r.sqlite_rc==expected_code && r.acknowledgement_event==15);
    CHECK(call(b,HSB_ROLLBACK).acknowledgement_event==22);
    hsb_error_frame_release(frame);
}
static void missing_path_is_not_created(const char *filename) {
    CHECK(access(filename,F_OK)==-1 && errno==ENOENT);
    hia_sqlite_bridge *b=created(filename); hsb_durable_open_result p; hsb_error_frame *frame=NULL;
    hsb_result r=profile_open(b,&p,&frame);
    CHECK((r.sqlite_rc&255)==SQLITE_CANTOPEN && r.acknowledgement_event==3 && !r.connection_slot_live);
    CHECK(p.first_failure_stage==HSB_DURABLE_OPEN_OPEN_FAILURE && !p.extended_codes_called
        && !p.busy_timeout_called && !p.pragmas_called);
    CHECK(access(filename,F_OK)==-1 && errno==ENOENT && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(frame);
}
static double elapsed_seconds(struct timespec start,struct timespec end) {
    return (double)(end.tv_sec-start.tv_sec)+(double)(end.tv_nsec-start.tv_nsec)/1000000000.0;
}
static void real_busy_wait_and_initializer_failure(const char *filename,const char *locked_filename) {
    hia_sqlite_bridge *b=created(filename); open_ok(b);
    sqlite3 *locker=fixture_open(filename,SQLITE_OPEN_READWRITE);
    CHECK(sqlite3_exec(locker,"BEGIN IMMEDIATE",NULL,NULL,NULL)==SQLITE_OK);
    struct timespec start,end; CHECK(clock_gettime(CLOCK_MONOTONIC,&start)==0);
    hsb_expected e=expected(b); hsb_result r; hsb_error_frame *frame=NULL;
    CHECK(hsb_call_captured(b,HSB_BEGIN,0,&e,&r,&frame)==HSB_OK);
    CHECK(clock_gettime(CLOCK_MONOTONIC,&end)==0);
    CHECK((r.sqlite_rc&255)==SQLITE_BUSY && r.acknowledgement_event==6);
    /* Generous floor detects a missing/default-zero timeout; the owned runner
     * retains the real duration and separately enforces its 60-second budget. */
    CHECK(elapsed_seconds(start,end)>=4.0);
    hsb_error_view v; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&v)==HSB_OK);
    CHECK(v.capture_status==HSB_ERROR_CAPTURED && (v.sqlite_extended_code&255)==SQLITE_BUSY);
    hsb_error_frame_release(frame);
    CHECK(sqlite3_exec(locker,"ROLLBACK",NULL,NULL,NULL)==SQLITE_OK && sqlite3_close(locker)==SQLITE_OK);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);

    fresh_file(locked_filename); locker=fixture_open(locked_filename,SQLITE_OPEN_READWRITE);
    CHECK(sqlite3_exec(locker,"CREATE TABLE durable_initializer_fixture(x INTEGER); BEGIN IMMEDIATE; "
        "INSERT INTO durable_initializer_fixture VALUES(1)",NULL,NULL,NULL)==SQLITE_OK);
    b=created(locked_filename); hsb_durable_open_result p; r=profile_open(b,&p,&frame);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==3 && !r.connection_slot_live);
    CHECK(p.first_failure_stage==HSB_DURABLE_OPEN_PRAGMA_FAILURE
        && (p.first_failure_rc&255)==SQLITE_BUSY && p.pragmas_called && !p.configuration_calls_succeeded);
    CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&v)==HSB_OK);
    CHECK(v.capture_status==HSB_ERROR_CAPTURED && (v.sqlite_return_code&255)==SQLITE_BUSY);
    CHECK(r.cleanup_sqlite_rc==SQLITE_OK); hsb_error_frame_release(frame);
    CHECK(sqlite3_exec(locker,"ROLLBACK",NULL,NULL,NULL)==SQLITE_OK && sqlite3_close(locker)==SQLITE_OK);
    /* Explicit caller-selected new open after a returned failure, not an
     * automatic retry within the bridge or a business write replay. */
    open_ok(b); CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
}
int main(int argc,char **argv) {
    CHECK(argc==2 && argv[1][0]=='/');
    char absent[4096],locked[4096];
    int n=snprintf(absent,sizeof(absent),"%s.absent",argv[1]); CHECK(n>0 && (size_t)n<sizeof(absent));
    n=snprintf(locked,sizeof(locked),"%s.initializer-locked",argv[1]); CHECK(n>0 && (size_t)n<sizeof(locked));
    missing_path_is_not_created(absent);
    fresh_file(argv[1]); sqlite3 *setup=fixture_open(argv[1],SQLITE_OPEN_READWRITE);
    CHECK(sqlite3_exec(setup,original_local_lease_outbox_migration,NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_exec(setup,
        "CREATE TABLE durable_profile_parent(id TEXT PRIMARY KEY) STRICT; "
        "CREATE TABLE durable_profile_child(parent_id TEXT REFERENCES durable_profile_parent(id)) STRICT; "
        "CREATE TRIGGER durable_profile_fk_probe AFTER INSERT ON cognitive_local_events "
        "WHEN NEW.occurrence_key='fk-probe' BEGIN INSERT INTO durable_profile_child VALUES('missing'); END; "
        "CREATE TRIGGER durable_profile_replace_probe AFTER INSERT ON cognitive_local_events "
        "WHEN NEW.occurrence_key='replace-probe' BEGIN INSERT OR REPLACE INTO cognitive_local_events "
        "SELECT * FROM cognitive_local_events WHERE event_id='committed-event'; END;",
        NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_close(setup)==SQLITE_OK);
    hia_sqlite_bridge *b=created(argv[1]); open_ok(b); read_wal_and_committed_row(argv[1],0);
    CHECK(call(b,HSB_BEGIN).acknowledgement_event==5); prepare_event(b,1,"committed-event","normal");
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_OK && r.sqlite_rc==SQLITE_DONE
        && r.acknowledgement_event==12 && row==NULL);
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15 && call(b,HSB_COMMIT).acknowledgement_event==18);
    read_wal_and_committed_row(argv[1],1);
    for (int reopen=0;reopen!=2;++reopen) {
        CHECK(call(b,HSB_BEGIN).acknowledgement_event==5); prepare_event(b,2,"fk-event","fk-probe");
        actual_extended_failure(b,SQLITE_CONSTRAINT_FOREIGNKEY);
        CHECK(call(b,HSB_BEGIN).acknowledgement_event==5); prepare_event(b,2,"replace-event","replace-probe");
        actual_extended_failure(b,SQLITE_CONSTRAINT_TRIGGER);
        read_wal_and_committed_row(argv[1],1);
        CHECK(call(b,HSB_CLOSE).acknowledgement_event==24);
        e=expected(b); CHECK(hsb_call(b,HSB_OPEN,0,&e,&r)==HSB_ARGUMENT);
        if (!reopen) open_ok(b);
    }
    CHECK(hsb_destroy(b)==HSB_OK);
    real_busy_wait_and_initializer_failure(argv[1],locked);
    read_wal_and_committed_row(argv[1],1);
    puts("ACTUAL_SQLITE_DURABLE_OPEN_PROFILE_WITH_ACTUAL_HIA_ONLY_OK"); return 0;
}
