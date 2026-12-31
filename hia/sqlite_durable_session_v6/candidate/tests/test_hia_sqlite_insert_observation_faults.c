/* Root only. Real HIA policy, deterministic foreign facts, no SQLite DB.
 * The same bridge.o as all real-provider fixtures must be linked here.
 */
#include "hia_sqlite_insert_observation.h"
#include "fake_sqlite_for_bridge.h"
#include <limits.h>
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"insert-fault line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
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
    hsb_result r; hsb_expected e=expected(b);
    CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
static hia_sqlite_bridge *opened(void) {
    fake_sqlite_reset(); hia_sqlite_bridge *b=NULL;
    const char path[]="/root-owned-new-insert-observation-fixture.sqlite3";
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)path,strlen(path),&b)==HSB_OK);
    CHECK(call(b,HSB_OPEN).acknowledgement_event==2);
    CHECK(call(b,HSB_BEGIN).acknowledgement_event==5);
    return b;
}
static void prepare_insert(hia_sqlite_bridge *b) {
    hsb_bind_value values[13]={text("lease"),integer(3),text("event"),text("occurrence"),
        text("owner"),integer(1),text("fence"),text("reconcile_committed"),text("{}"),
        text("payload"),text("previous"),text("event-hash"),integer(42)};
    fake_sqlite.parameter_count=13; fake_sqlite.column_count=0;
    hsb_result r; hsb_expected e=expected(b);
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_INSERT_EVENT,values,13,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==8 && r.sqlite_rc==SQLITE_OK
        && r.bind_sqlite_rc==SQLITE_OK && r.data_status==HSB_DATA_OK);
}
static void close_active(hia_sqlite_bridge *b) {
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15);
    CHECK(call(b,HSB_ROLLBACK).acknowledgement_event==22);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24);
    CHECK(hsb_destroy(b)==HSB_OK);
}
static void ordered_once(void) {
    CHECK(fake_sqlite.metadata_rowid_reads==1 && fake_sqlite.metadata_changes_reads==1);
    CHECK(fake_sqlite.metadata_rowid_at==1 && fake_sqlite.metadata_changes_at==2
        && fake_sqlite.metadata_autocommit_at==3);
}
static void not_read(void) {
    CHECK(fake_sqlite.metadata_rowid_reads==0 && fake_sqlite.metadata_changes_reads==0);
}
static void old_apis_do_not_read_metadata(void) {
    for (int captured=0;captured!=2;++captured) {
        hia_sqlite_bridge *b=opened(); prepare_insert(b);
        fake_sqlite.metadata_track=1; fake_sqlite.metadata_changes=1;
        hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL; hsb_error_frame *frame=NULL;
        int status=captured ? hsb_step_reconcile_captured(b,&e,&r,&row,&frame)
                            : hsb_step_reconcile(b,&e,&r,&row);
        CHECK(status==HSB_OK && r.sqlite_rc==SQLITE_DONE && r.acknowledgement_event==12 && row==NULL);
        not_read(); CHECK(fake_sqlite.metadata_autocommit_at==1);
        hsb_error_frame_release(frame); close_active(b);
    }
}
static void counts_are_observations_not_write_predicates(void) {
    const int counts[]={0,1,2,INT_MAX,-1};
    for (size_t i=0;i<sizeof(counts)/sizeof(counts[0]);++i) {
        hia_sqlite_bridge *b=opened(); prepare_insert(b);
        fake_sqlite.metadata_track=1; fake_sqlite.metadata_changes=counts[i];
        fake_sqlite.metadata_rowid=INT64_MIN;
        hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
        hsb_insert_observation observation; memset(&observation,0xa5,sizeof(observation));
        CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,&observation)==HSB_OK);
        CHECK(r.sqlite_rc==SQLITE_DONE && r.acknowledgement_event==12
            && r.data_status==HSB_DATA_OK && row==NULL);
        CHECK(observation.version==1 && observation.statement_id==HSB_RECONCILE_INSERT_EVENT);
        CHECK(observation.status==(uint64_t)(counts[i]<0 ? HSB_INSERT_OBSERVED_NEGATIVE_CHANGES
                                                        : HSB_INSERT_OBSERVED_NONNEGATIVE));
        CHECK(observation.changes==counts[i] && observation.last_insert_rowid==INT64_MIN);
        CHECK(observation.accepted_pending_state[1]==e.owner
            && observation.accepted_pending_state[2]==e.database
            && observation.accepted_pending_state[3]==e.revision+1
            && observation.accepted_pending_state[4]==e.connection_generation
            && observation.accepted_pending_state[6]==e.transaction_generation
            && observation.accepted_pending_state[9]==e.statement_generation
            && observation.accepted_pending_state[14]==e.revision+1);
        ordered_once();
        hsb_insert_observation retained=observation;
        close_active(b);
        CHECK(memcmp(&retained,&observation,sizeof(retained))==0);
    }
}
static void other_sql_and_row_do_not_read_metadata(void) {
    hia_sqlite_bridge *b=opened();
    hsb_bind_value value=text("lease"); hsb_expected e=expected(b); hsb_result r;
    fake_sqlite.parameter_count=1; fake_sqlite.column_count=1; fake_sqlite.column_types[0]=SQLITE_NULL;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_NEXT_EVENT_SEQUENCE,&value,1,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==8);
    fake_sqlite.metadata_track=1;
    for (int row_result=1;row_result>=0;--row_result) {
        fake_sqlite.step_rc=row_result ? SQLITE_ROW : SQLITE_DONE;
        hsb_row *row=NULL; hsb_insert_observation observation; e=expected(b);
        CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,&observation)==HSB_OK);
        CHECK(observation.status==HSB_INSERT_NOT_OBSERVED && observation.statement_id==0);
        CHECK((row_result && row!=NULL && r.acknowledgement_event==11)
            || (!row_result && row==NULL && r.acknowledgement_event==12));
        hsb_row_release(row); not_read();
    }
    close_active(b);

    b=opened(); prepare_insert(b); fake_sqlite.step_rc=SQLITE_ROW;
    hsb_row *row=NULL; hsb_insert_observation observation; e=expected(b);
    CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,&observation)==HSB_OK);
    CHECK(r.acknowledgement_event==11 && observation.status==HSB_INSERT_NOT_OBSERVED
        && observation.statement_id==HSB_RECONCILE_INSERT_EVENT);
    hsb_row_release(row); not_read(); close_active(b);
}
static void failed_step_keeps_primary_error_and_no_observation(void) {
    hia_sqlite_bridge *b=opened(); prepare_insert(b);
    fake_sqlite.step_rc=SQLITE_IOERR; fake_sqlite.error_code_override=1;
    fake_sqlite.error_extended_code=SQLITE_IOERR_READ; fake_sqlite.error_message="original step read error";
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    hsb_insert_observation observation; hsb_error_frame *frame=NULL;
    CHECK(hsb_step_reconcile_observed_captured(b,&e,&r,&row,&observation,&frame)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_IOERR && r.acknowledgement_event==13 && row==NULL);
    CHECK(observation.status==HSB_INSERT_NOT_OBSERVED
        && observation.statement_id==HSB_RECONCILE_INSERT_EVENT);
    hsb_error_view view; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&view)==HSB_OK);
    CHECK(view.capture_status==HSB_ERROR_CAPTURED && view.sqlite_extended_code==SQLITE_IOERR_READ);
    CHECK(view.message_bytes==24 && memcmp(view.message,"original step read error",24)==0);
    not_read(); close_active(b); hsb_error_frame_release(frame);
}
static void refusals_do_not_read_or_claim_an_admitted_state(void) {
    hia_sqlite_bridge *b=opened(); prepare_insert(b);
    hsb_expected e=expected(b); --e.revision; hsb_result r; hsb_row *row=NULL;
    hsb_insert_observation observation; memset(&observation,0xa5,sizeof(observation));
    CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,&observation)==HSB_POLICY_REFUSED);
    CHECK(observation.version==1 && observation.status==HSB_INSERT_NOT_OBSERVED
        && observation.statement_id==0 && observation.accepted_pending_state[14]==0);
    not_read(); CHECK(fake_sqlite.steps==0);
    e=expected(b);
    CHECK(hsb_step_reconcile_observed(b,&e,&r,NULL,&observation)==HSB_ARGUMENT);
    CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,NULL)==HSB_ARGUMENT);
    CHECK(hsb_step_reconcile_observed_captured(b,&e,&r,&row,&observation,NULL)==HSB_ARGUMENT);
    not_read(); CHECK(fake_sqlite.steps==0); close_active(b);
}
static void later_finalize_error_cannot_rewrite_observation(void) {
    hia_sqlite_bridge *b=opened(); prepare_insert(b);
    fake_sqlite.metadata_track=1; fake_sqlite.metadata_changes=1; fake_sqlite.metadata_rowid=57;
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    hsb_insert_observation observation; hsb_error_frame *step_frame=NULL;
    CHECK(hsb_step_reconcile_observed_captured(b,&e,&r,&row,&observation,&step_frame)==HSB_OK);
    CHECK(r.acknowledgement_event==12 && observation.changes==1); ordered_once();
    hsb_insert_observation retained=observation;
    fake_sqlite.finalize_rc=SQLITE_IOERR; fake_sqlite.cleanup_error_message="later finalize failure";
    hsb_error_frame *cleanup_frame=NULL; e=expected(b);
    CHECK(hsb_call_captured(b,HSB_FINALIZE,0,&e,&r,&cleanup_frame)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_IOERR && r.acknowledgement_event==15);
    CHECK(memcmp(&retained,&observation,sizeof(retained))==0);
    CHECK(call(b,HSB_ROLLBACK).acknowledgement_event==22);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(cleanup_frame); hsb_error_frame_release(step_frame);
}
typedef struct {
    hia_sqlite_bridge *bridge; hsb_expected expected;
    hsb_result result; hsb_row *row; hsb_insert_observation observation;
    hsb_error_frame *errors; int status;
} step_thread;
static void *observed_step_thread(void *raw) {
    step_thread *t=raw;
    t->status=hsb_step_reconcile_observed_captured(t->bridge,&t->expected,&t->result,
        &t->row,&t->observation,&t->errors); return NULL;
}
static void cancel_preserves_original_ticket_and_does_not_free_handles(void) {
    hia_sqlite_bridge *b=opened(); prepare_insert(b);
    fake_sqlite.block_step=1; fake_sqlite.metadata_track=1;
    fake_sqlite.metadata_changes=1; fake_sqlite.metadata_rowid=99;
    step_thread t={0}; t.bridge=b; t.expected=expected(b); pthread_t thread;
    CHECK(pthread_create(&thread,NULL,observed_step_thread,&t)==0);
    fake_sqlite_wait_blocked();
    hsb_result pending; CHECK(hsb_snapshot(b,&pending)==HSB_OK);
    CHECK(pending.state[14]!=0 && !pending.physical_slots_known);
    hsb_expected e=hsb_expected_from_result(&pending); hsb_result cancelled;
    CHECK(hsb_cancel(b,&e,&cancelled)==HSB_OK && cancelled.state[13]==1);
    e=hsb_expected_from_result(&cancelled); hsb_result refused;
    CHECK(hsb_call(b,HSB_FINALIZE,0,&e,&refused)==HSB_BUSY && fake_sqlite.finalizes==0);
    fake_sqlite_release(); CHECK(pthread_join(thread,NULL)==0);
    CHECK(t.status==HSB_OK && t.result.sqlite_rc==SQLITE_DONE
        && t.result.acknowledgement_event==12 && t.result.state[13]==1 && t.row==NULL);
    CHECK(t.observation.changes==1 && t.observation.last_insert_rowid==99);
    CHECK(memcmp(t.observation.accepted_pending_state,pending.state,sizeof(pending.state))==0);
    CHECK(t.observation.accepted_pending_state[14]!=0 && t.observation.accepted_pending_state[13]==0);
    ordered_once(); close_active(b); hsb_error_frame_release(t.errors);
}
static void unknown_ack_does_not_turn_observation_into_commit_or_disposal_proof(void) {
    hia_sqlite_bridge *b=opened(); prepare_insert(b);
    fake_sqlite.step_auto=1; fake_sqlite.metadata_track=1;
    fake_sqlite.metadata_changes=1; fake_sqlite.metadata_rowid=88;
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL; hsb_insert_observation observation;
    CHECK(hsb_step_reconcile_observed(b,&e,&r,&row,&observation)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_DONE && r.acknowledgement_event==25
        && observation.status==HSB_INSERT_OBSERVED_NONNEGATIVE && observation.changes==1);
    ordered_once(); hsb_insert_observation retained=observation;
    e=expected(b); CHECK(hsb_dispose_quarantine(b,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==26 && !r.connection_slot_live && !r.statement_slot_live);
    CHECK(memcmp(&retained,&observation,sizeof(retained))==0);
    CHECK(hsb_destroy(b)==HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    /* One deliberately unresolved policy allocation remains until this isolated
     * fixture process exits. No fabricated business readback or resolver. */
}
int main(void) {
    old_apis_do_not_read_metadata();
    counts_are_observations_not_write_predicates();
    other_sql_and_row_do_not_read_metadata();
    failed_step_keeps_primary_error_and_no_observation();
    refusals_do_not_read_or_claim_an_admitted_state();
    later_finalize_error_cannot_rewrite_observation();
    cancel_preserves_original_ticket_and_does_not_free_handles();
    unknown_ack_does_not_turn_observation_into_commit_or_disposal_proof();
    puts("INSERT_OBSERVATION_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK"); return 0;
}
