/* Root only: actual HIA policy, deterministic provider facts, no real DB.
 * Link the same bridge.o used by all actual-provider fixtures.
 */
#include "hia_sqlite_durable_open.h"
#include "fake_sqlite_for_bridge.h"
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"durable-fault line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static const char path[]="/root-owned-durable-profile-fault-fixture.sqlite3";
static hsb_expected expected(hia_sqlite_bridge *b) {
    hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r);
}
static hsb_result call(hia_sqlite_bridge *b,enum hia_sqlite_bridge_call action) {
    hsb_result r; hsb_expected e=expected(b);
    CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
static hia_sqlite_bridge *created(void) {
    fake_sqlite_reset(); fake_sqlite.expected_durable_profile=1;
    hia_sqlite_bridge *b=NULL;
    CHECK(hsb_create_reconcile_durable_existing(41,73,(const unsigned char *)path,strlen(path),&b)==HSB_OK);
    return b;
}
static hsb_result opened(hia_sqlite_bridge *b,hsb_durable_open_result *profile,hsb_error_frame **frame) {
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,profile,frame)==HSB_OK);
    CHECK(profile->version==1 && profile->status==HSB_DURABLE_OPEN_CALLS_RETURNED);
    CHECK(profile->accepted_pending_state[1]==e.owner
        && profile->accepted_pending_state[2]==e.database
        && profile->accepted_pending_state[3]==e.revision+1
        && profile->accepted_pending_state[4]==e.connection_generation+1
        && profile->accepted_pending_state[14]==e.revision+1);
    return r;
}
static void error_is(hsb_error_frame *frame,enum hsb_error_slot slot,int rc,int extended,const char *message) {
    hsb_error_view v; CHECK(hsb_error_frame_read(frame,slot,&v)==HSB_OK);
    CHECK(v.capture_status==HSB_ERROR_CAPTURED && v.sqlite_return_code==rc
        && v.sqlite_extended_code==extended && v.message_bytes==strlen(message)
        && memcmp(v.message,message,v.message_bytes)==0);
}
static void no_configuration_calls(void) {
    CHECK(fake_sqlite.extended_codes_calls==0 && fake_sqlite.busy_timeout_calls==0
        && fake_sqlite.pragma_calls==0);
}
static void profile_admission_and_legacy_route_are_distinct(void) {
    fake_sqlite_reset(); hia_sqlite_bridge *b=NULL;
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)path,strlen(path),&b)==HSB_OK);
    hsb_expected e=expected(b); hsb_result r; hsb_durable_open_result p; hsb_error_frame *frame=NULL;
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,&p,&frame)==HSB_ARGUMENT);
    CHECK(p.status==HSB_DURABLE_OPEN_NOT_ADMITTED && p.accepted_pending_state[14]==0);
    CHECK(fake_sqlite.opens==0); hsb_error_frame_release(frame);
    CHECK(call(b,HSB_OPEN).acknowledgement_event==2); no_configuration_calls();
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);

    b=created(); e=expected(b);
    CHECK(hsb_call(b,HSB_OPEN,0,&e,&r)==HSB_ARGUMENT && fake_sqlite.opens==0);
    CHECK(hsb_call_captured(b,HSB_OPEN,0,&e,&r,&frame)==HSB_ARGUMENT && fake_sqlite.opens==0);
    hsb_error_frame_release(frame);
    ++e.revision;
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,&p,&frame)==HSB_POLICY_REFUSED);
    CHECK(p.status==0 && p.accepted_pending_state[14]==0 && fake_sqlite.opens==0);
    hsb_error_frame_release(frame); e=expected(b);
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,NULL,&frame)==HSB_ARGUMENT && frame==NULL);
    CHECK(hsb_open_reconcile_durable_existing(b,&e,&r,&p,NULL)==HSB_ARGUMENT);
    CHECK(p.version==1 && p.status==0 && fake_sqlite.opens==0);
    CHECK(hsb_destroy(b)==HSB_OK);
}
static void successful_order_and_each_reopen_are_fixed(void) {
    hia_sqlite_bridge *b=created();
    for (int pass=0;pass!=2;++pass) {
        hsb_durable_open_result p; hsb_error_frame *frame=NULL;
        int clock=fake_sqlite.profile_clock;
        hsb_result r=opened(b,&p,&frame);
        CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==2 && r.connection_slot_live);
        CHECK(p.open_flags==(SQLITE_OPEN_URI|SQLITE_OPEN_NOMUTEX|SQLITE_OPEN_PRIVATECACHE|SQLITE_OPEN_READWRITE));
        CHECK(!(p.open_flags&SQLITE_OPEN_CREATE) && p.open_had_handle==1 && p.busy_timeout_ms==5000);
        CHECK(p.extended_codes_called==1 && p.extended_codes_rc==SQLITE_OK
            && p.busy_timeout_called==1 && p.busy_timeout_rc==SQLITE_OK
            && p.pragmas_called==1 && p.pragmas_rc==SQLITE_OK
            && p.first_failure_stage==0 && p.first_failure_rc==-1 && p.configuration_calls_succeeded==1);
        CHECK(fake_sqlite.profile_open_at==clock+1 && fake_sqlite.profile_extended_at==clock+2
            && fake_sqlite.profile_busy_at==clock+3 && fake_sqlite.profile_pragma_at==clock+4
            && fake_sqlite.profile_autocommit_at==clock+5 && fake_sqlite.observed_busy_ms==5000);
        hsb_error_view v; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&v)==HSB_OK);
        CHECK(v.capture_status==HSB_ERROR_NOT_CALLED);
        hsb_durable_open_result saved=p;
        CHECK(call(b,HSB_CLOSE).acknowledgement_event==24);
        CHECK(memcmp(&saved,&p,sizeof(p))==0); hsb_error_frame_release(frame);
        hsb_expected e=expected(b);
        CHECK(hsb_call(b,HSB_OPEN,0,&e,&r)==HSB_ARGUMENT);
    }
    CHECK(fake_sqlite.opens==2 && fake_sqlite.busy_timeout_calls==2 && fake_sqlite.pragma_calls==2);
    CHECK(hsb_destroy(b)==HSB_OK);
}
static void original_ignored_extended_return_is_not_a_new_gate(void) {
    hia_sqlite_bridge *b=created(); fake_sqlite.extended_codes_rc=SQLITE_MISUSE;
    hsb_durable_open_result p; hsb_error_frame *frame=NULL; hsb_result r=opened(b,&p,&frame);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==2
        && p.extended_codes_rc==SQLITE_MISUSE && p.configuration_calls_succeeded==1);
    CHECK(fake_sqlite.error_code_reads==0 && fake_sqlite.error_message_reads==0);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(frame);
}
static void open_failures_and_null_handle_precede_configuration(void) {
    hia_sqlite_bridge *b=created(); fake_sqlite.open_rc=SQLITE_CANTOPEN;
    fake_sqlite.error_message="open failure";
    hsb_durable_open_result p; hsb_error_frame *frame=NULL; hsb_result r=opened(b,&p,&frame);
    CHECK(r.sqlite_rc==SQLITE_CANTOPEN && r.cleanup_sqlite_rc==SQLITE_OK
        && r.acknowledgement_event==3 && !r.connection_slot_live);
    CHECK(p.first_failure_stage==HSB_DURABLE_OPEN_OPEN_FAILURE && p.first_failure_rc==SQLITE_CANTOPEN);
    error_is(frame,HSB_ERROR_PRIMARY,SQLITE_CANTOPEN,SQLITE_CANTOPEN,"open failure");
    CHECK(fake_sqlite.profile_error_message_at<fake_sqlite.profile_close_at);
    no_configuration_calls(); CHECK(hsb_destroy(b)==HSB_OK); hsb_error_frame_release(frame);
    const int null_codes[]={SQLITE_NOMEM,SQLITE_OK};
    for (size_t i=0;i<sizeof(null_codes)/sizeof(null_codes[0]);++i) {
        b=created(); fake_sqlite.open_rc=null_codes[i]; fake_sqlite.open_nonnull=0;
        r=opened(b,&p,&frame);
        CHECK(r.sqlite_rc==null_codes[i] && r.acknowledgement_event==3
            && r.cleanup_sqlite_rc==-1 && !r.connection_slot_live);
        CHECK(p.open_had_handle==0 && p.first_failure_stage==HSB_DURABLE_OPEN_OPEN_FAILURE
            && p.first_failure_rc==null_codes[i] && !p.configuration_calls_succeeded);
        hsb_error_view v; CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&v)==HSB_OK);
        CHECK(v.capture_status==(null_codes[i]==SQLITE_OK ? HSB_ERROR_NOT_CALLED : HSB_ERROR_NO_CONNECTION));
        no_configuration_calls(); CHECK(fake_sqlite.closes==0 && hsb_destroy(b)==HSB_OK);
        hsb_error_frame_release(frame);
    }
}
static void first_configuration_failure_is_owned_before_cleanup(void) {
    for (int stage=2;stage<=3;++stage) {
        for (int close_fails=0;close_fails!=2;++close_fails) {
            hia_sqlite_bridge *b=created();
            if (stage==2) fake_sqlite.busy_timeout_rc=SQLITE_IOERR;
            else fake_sqlite.pragma_rc=SQLITE_IOERR;
            fake_sqlite.error_code_override=1; fake_sqlite.error_extended_code=SQLITE_IOERR_READ;
            fake_sqlite.error_message="initializer failed first";
            fake_sqlite.close_rc=close_fails ? SQLITE_BUSY : SQLITE_OK;
            fake_sqlite.cleanup_error_message="separate close failure";
            hsb_durable_open_result p; hsb_error_frame *frame=NULL; hsb_result r=opened(b,&p,&frame);
            CHECK(r.sqlite_rc==SQLITE_OK && p.first_failure_stage==stage && p.first_failure_rc==SQLITE_IOERR);
            CHECK(p.configuration_calls_succeeded==0 && p.busy_timeout_called==1
                && p.pragmas_called==(stage==3) && fake_sqlite.pragma_calls==(stage==3));
            CHECK(r.acknowledgement_event==(close_fails ? 25u : 3u)
                && r.connection_slot_live==close_fails);
            error_is(frame,HSB_ERROR_PRIMARY,SQLITE_IOERR,SQLITE_IOERR_READ,"initializer failed first");
            if (close_fails) {
                error_is(frame,HSB_ERROR_CLEANUP,SQLITE_BUSY,SQLITE_BUSY,"separate close failure");
                CHECK(hsb_destroy(b)==HSB_RESOURCES_OR_UNKNOWN_REMAIN);
                fake_sqlite.close_rc=SQLITE_OK;
                hsb_expected e=expected(b); CHECK(hsb_dispose_quarantine(b,&e,&r)==HSB_OK);
                CHECK(r.acknowledgement_event==26 && !r.connection_slot_live);
                /* Physical disposal only: no business outcome resolver is called. */
            } else CHECK(fake_sqlite.profile_error_message_at<fake_sqlite.profile_close_at);
            CHECK(hsb_destroy(b)==HSB_OK); hsb_error_frame_release(frame);
        }
    }
}
static void successful_calls_with_inconsistent_transaction_fact_stay_quarantined(void) {
    hia_sqlite_bridge *b=created(); fake_sqlite.pragma_auto=0;
    hsb_durable_open_result p; hsb_error_frame *frame=NULL; hsb_result r=opened(b,&p,&frame);
    CHECK(p.configuration_calls_succeeded==1 && p.first_failure_stage==0);
    CHECK(r.sqlite_rc==SQLITE_OK && r.acknowledgement_event==25 && r.connection_slot_live);
    CHECK(hsb_destroy(b)==HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    hsb_expected e=expected(b); CHECK(hsb_dispose_quarantine(b,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==26 && !r.connection_slot_live && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(frame);
}
typedef struct {
    hia_sqlite_bridge *bridge; hsb_expected expected; hsb_result result;
    hsb_durable_open_result profile; hsb_error_frame *errors; int status;
} open_thread;
static void *run_open(void *raw) {
    open_thread *t=raw;
    t->status=hsb_open_reconcile_durable_existing(t->bridge,&t->expected,&t->result,&t->profile,&t->errors);
    return NULL;
}
static void cancel_refusal_during_initialization_preserves_handle_and_ticket(void) {
    for (int stage=2;stage<=3;++stage) {
        for (int fails=0;fails!=2;++fails) {
            hia_sqlite_bridge *b=created();
            fake_sqlite.block_busy_timeout=stage==2; fake_sqlite.block_pragmas=stage==3;
            if (stage==2) fake_sqlite.busy_timeout_rc=fails ? SQLITE_IOERR : SQLITE_OK;
            else fake_sqlite.pragma_rc=fails ? SQLITE_IOERR : SQLITE_OK;
            open_thread t={0}; t.bridge=b; t.expected=expected(b); pthread_t thread;
            CHECK(pthread_create(&thread,NULL,run_open,&t)==0); fake_sqlite_wait_blocked();
            hsb_result pending; CHECK(hsb_snapshot(b,&pending)==HSB_OK);
            CHECK(pending.state[14]!=0 && !pending.physical_slots_known);
            hsb_expected e=hsb_expected_from_result(&pending); hsb_result r;
            CHECK(hsb_cancel(b,&e,&r)==HSB_POLICY_REFUSED && r.semantic_code==8);
            CHECK(memcmp(r.state,pending.state,sizeof(pending.state))==0);
            e=hsb_expected_from_result(&r);
            CHECK(hsb_call(b,HSB_CLOSE,0,&e,&r)==HSB_BUSY);
            CHECK(hsb_dispose_quarantine(b,&e,&r)==HSB_BUSY && fake_sqlite.closes==0);
            fake_sqlite_release(); CHECK(pthread_join(thread,NULL)==0);
            CHECK(t.status==HSB_OK && t.result.acknowledgement_event==(fails ? 3u : 2u)
                && t.result.state[13]==0 && t.result.state[14]==0);
            CHECK(memcmp(t.profile.accepted_pending_state,pending.state,sizeof(pending.state))==0);
            CHECK(t.profile.accepted_pending_state[13]==0 && t.profile.configuration_calls_succeeded==!fails);
            if (!fails) CHECK(call(b,HSB_CLOSE).acknowledgement_event==24);
            CHECK(hsb_destroy(b)==HSB_OK); hsb_error_frame_release(t.errors);
        }
    }
}
int main(void) {
    profile_admission_and_legacy_route_are_distinct();
    successful_order_and_each_reopen_are_fixed();
    original_ignored_extended_return_is_not_a_new_gate();
    open_failures_and_null_handle_precede_configuration();
    first_configuration_failure_is_owned_before_cleanup();
    successful_calls_with_inconsistent_transaction_fact_stay_quarantined();
    cancel_refusal_during_initialization_preserves_handle_and_ticket();
    puts("DURABLE_OPEN_PROFILE_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK"); return 0;
}
