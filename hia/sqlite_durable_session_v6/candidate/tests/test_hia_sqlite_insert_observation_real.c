/* Root only: actual locked SQLite + same actual bridge.o + actual HIA policy.
 * Exact original migration/SQL10, synthetic well-shaped test values. This does
 * not verify business digests, original writer routing or durable recovery.
 */
#include "hia_sqlite_insert_observation.h"
#include <fcntl.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "original_local_lease_outbox_migration.inc"
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"insert-real line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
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
static hia_sqlite_bridge *begin(const char *filename) {
    hia_sqlite_bridge *b=NULL;
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)filename,strlen(filename),&b)==HSB_OK);
    CHECK(call(b,HSB_OPEN).acknowledgement_event==2);
    CHECK(call(b,HSB_BEGIN).acknowledgement_event==5); return b;
}
static void prepare(hia_sqlite_bridge *b,int64_t sequence,const char *id,const char *occurrence) {
    hsb_bind_value values[13]={text("lease"),integer(sequence),text(id),text(occurrence),
        text("00000000-0000-0000-0000-000000000041"),integer(1),text("fence"),
        text("reconcile_committed"),text("{}"),text(digest_shape),text(digest_shape),
        text(digest_shape),integer(42)};
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_INSERT_EVENT,values,13,&e,&r)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==8
        && r.data_status==HSB_DATA_OK && r.bind_sqlite_rc==SQLITE_OK);
}
static hsb_insert_observation observed_done(hia_sqlite_bridge *b) {
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    hsb_insert_observation observation; hsb_error_frame *frame=NULL;
    CHECK(hsb_step_reconcile_observed_captured(b,&e,&r,&row,&observation,&frame)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_DONE && r.acknowledgement_event==12
        && r.data_status==HSB_DATA_OK && row==NULL);
    CHECK(observation.version==1 && observation.status==HSB_INSERT_OBSERVED_NONNEGATIVE
        && observation.statement_id==HSB_RECONCILE_INSERT_EVENT
        && observation.accepted_pending_state[14]==e.revision+1);
    hsb_error_view error; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&error)==HSB_OK);
    CHECK(error.capture_status==HSB_ERROR_NOT_CALLED);
    hsb_error_frame_release(frame); return observation;
}
static void finish(hia_sqlite_bridge *b,int commit) {
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15);
    CHECK(call(b,commit ? HSB_COMMIT : HSB_ROLLBACK).acknowledgement_event==(commit ? 18u : 22u));
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
}
static int64_t committed_rowid(const char *filename,const char *event_id) {
    sqlite3 *db=NULL; sqlite3_stmt *statement=NULL;
    CHECK(sqlite3_open_v2(filename,&db,SQLITE_OPEN_READONLY|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db,"SELECT rowid FROM cognitive_local_events WHERE event_id=?",-1,&statement,NULL)==SQLITE_OK);
    CHECK(sqlite3_bind_text64(statement,1,event_id,(sqlite3_uint64)strlen(event_id),SQLITE_TRANSIENT,SQLITE_UTF8)==SQLITE_OK);
    int rc=sqlite3_step(statement); int64_t rowid=0;
    if (rc==SQLITE_ROW) {
        rowid=(int64_t)sqlite3_column_int64(statement,0);
        CHECK(rowid>0 && sqlite3_step(statement)==SQLITE_DONE);
    } else CHECK(rc==SQLITE_DONE);
    CHECK(sqlite3_finalize(statement)==SQLITE_OK && sqlite3_close(db)==SQLITE_OK);
    return rowid;
}
int main(int argc,char **argv) {
    CHECK(argc==2 && argv[1][0]=='/');
    int fd=open(argv[1],O_WRONLY|O_CREAT|O_EXCL,0600); CHECK(fd>=0 && close(fd)==0);
    sqlite3 *setup=NULL;
    CHECK(sqlite3_open_v2(argv[1],&setup,SQLITE_OPEN_READWRITE|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    CHECK(sqlite3_exec(setup,original_local_lease_outbox_migration,NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_exec(setup,
        "CREATE TRIGGER insertion_probe_ignore BEFORE INSERT ON cognitive_local_events "
        "WHEN NEW.occurrence_key='ignored' BEGIN SELECT RAISE(IGNORE); END",NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_close(setup)==SQLITE_OK);

    hia_sqlite_bridge *b=begin(argv[1]); prepare(b,1,"committed-event","normal");
    hsb_insert_observation committed=observed_done(b);
    CHECK(committed.changes==1 && committed.last_insert_rowid>0);
    hsb_insert_observation retained=committed;
    finish(b,1);
    CHECK(memcmp(&committed,&retained,sizeof(committed))==0);
    CHECK(committed_rowid(argv[1],"committed-event")==committed.last_insert_rowid);

    b=begin(argv[1]); prepare(b,2,"ignored-event","ignored");
    hsb_insert_observation ignored=observed_done(b);
    CHECK(ignored.changes==0 && ignored.last_insert_rowid==0);
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15);
    /* The original unobserved API still accepts this zero-row INSERT. */
    prepare(b,2,"legacy-ignored-event","ignored");
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_OK && r.sqlite_rc==SQLITE_DONE
        && r.acknowledgement_event==12 && row==NULL);
    finish(b,1); /* This is an actual successful COMMIT despite absent rows. */
    CHECK(committed_rowid(argv[1],"ignored-event")==0);
    CHECK(committed_rowid(argv[1],"legacy-ignored-event")==0);

    b=begin(argv[1]); prepare(b,2,"rolled-back-event","staged");
    hsb_insert_observation staged=observed_done(b);
    CHECK(staged.changes==1 && staged.last_insert_rowid>0);
    finish(b,0); CHECK(committed_rowid(argv[1],"rolled-back-event")==0);

    b=begin(argv[1]); prepare(b,1,"duplicate-sequence-event","constraint");
    hsb_insert_observation failed; hsb_error_frame *frame=NULL; e=expected(b);
    CHECK(hsb_step_reconcile_observed_captured(b,&e,&r,&row,&failed,&frame)==HSB_OK);
    CHECK((r.sqlite_rc&255)==SQLITE_CONSTRAINT && r.acknowledgement_event==13
        && row==NULL && failed.status==HSB_INSERT_NOT_OBSERVED);
    hsb_error_view error; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&error)==HSB_OK);
    CHECK(error.capture_status==HSB_ERROR_CAPTURED && (error.sqlite_extended_code&255)==SQLITE_CONSTRAINT);
    r=call(b,HSB_FINALIZE);
    CHECK((r.sqlite_rc&255)==SQLITE_CONSTRAINT && r.acknowledgement_event==15);
    CHECK(call(b,HSB_ROLLBACK).acknowledgement_event==22);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(frame);
    CHECK(committed_rowid(argv[1],"committed-event")==committed.last_insert_rowid);
    CHECK(committed_rowid(argv[1],"duplicate-sequence-event")==0);
    puts("ACTUAL_SQLITE_INSERT_OBSERVATION_RAISE_IGNORE_WITH_ACTUAL_HIA_ONLY_OK");
    return 0;
}
