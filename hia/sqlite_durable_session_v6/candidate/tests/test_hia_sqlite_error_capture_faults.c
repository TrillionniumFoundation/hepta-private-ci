/* Actual linked HIA policy; deterministic foreign error storage only.
 * This tests source proposals when root runs it, never a claim of SQLx runtime.
 */
#include "hia_sqlite_error_capture.h"
#include "fake_sqlite_for_bridge.h"
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"error-fault line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static hsb_expected expected(hia_sqlite_bridge *b) {
    hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r);
}
static hsb_result call(hia_sqlite_bridge *b,enum hia_sqlite_bridge_call action) {
    hsb_expected e=expected(b); hsb_result r; CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
static hia_sqlite_bridge *create(int begin) {
    fake_sqlite_reset(); fake_sqlite.parameter_count=2; fake_sqlite.column_count=10;
    for (size_t i=0;i!=12;++i) fake_sqlite.column_types[i]=SQLITE_NULL;
    hia_sqlite_bridge *b=NULL; const char *path="/error-snapshot-fixture-only.sqlite3";
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)path,strlen(path),&b)==HSB_OK);
    if (begin) CHECK(call(b,HSB_OPEN).acknowledgement_event==2 && call(b,HSB_BEGIN).acknowledgement_event==5);
    return b;
}
static void finish(hia_sqlite_bridge *b) {
    CHECK(call(b,HSB_ROLLBACK).acknowledgement_event==22);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
}
static hsb_error_view view(hsb_error_frame *frame,enum hsb_error_slot slot) {
    hsb_error_view result; CHECK(hsb_error_frame_read(frame,slot,&result)==HSB_OK); return result;
}
static const hsb_bind_value arguments[2]={
    {HSB_BIND_TEXT,{(const unsigned char *)"lease",5},0}, {HSB_BIND_I64,{NULL,0},4097}
};
static hsb_result prepare(hia_sqlite_bridge *b,hsb_error_frame **frame) {
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_prepare_reconcile_captured(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,arguments,2,&e,&r,frame)==HSB_OK);
    return r;
}
typedef struct { hia_sqlite_bridge *bridge; hsb_result result; hsb_error_frame *frame; } work;
static void *prepare_worker(void *opaque) {
    work *w=opaque; w->result=prepare(w->bridge,&w->frame); return NULL;
}
int main(void) {
    hia_sqlite_bridge *b=create(1); hsb_error_frame *frame=NULL;
    char primary[]={'m','a','i','n',(char)0xff,0};
    fake_sqlite.prepare_rc=SQLITE_CONSTRAINT;
    fake_sqlite.error_code_override=1; fake_sqlite.error_extended_code=SQLITE_CONSTRAINT_UNIQUE;
    fake_sqlite.error_message=primary;
    fake_sqlite.finalize_rc=SQLITE_IOERR;
    fake_sqlite.cleanup_error_code_override=1; fake_sqlite.cleanup_extended_code=SQLITE_IOERR_READ;
    fake_sqlite.cleanup_error_message="cleanup replacement";
    hsb_result r=prepare(b,&frame);
    CHECK(r.sqlite_rc==SQLITE_CONSTRAINT && r.cleanup_sqlite_rc==SQLITE_IOERR && r.acknowledgement_event==9);
    hsb_error_view original=view(frame,HSB_ERROR_PRIMARY),cleanup=view(frame,HSB_ERROR_CLEANUP);
    CHECK(original.capture_status==HSB_ERROR_CAPTURED && original.sqlite_extended_code==SQLITE_CONSTRAINT_UNIQUE);
    CHECK(original.sqlite_return_code==SQLITE_CONSTRAINT && original.message_bytes==5);
    CHECK(original.message[4]==0xff && memcmp(original.message,"main",4)==0);
    CHECK(cleanup.capture_status==HSB_ERROR_CAPTURED && cleanup.sqlite_extended_code==SQLITE_IOERR_READ);
    CHECK(cleanup.message_bytes==19 && memcmp(cleanup.message,"cleanup replacement",19)==0);
    primary[0]='x'; finish(b);
    CHECK(original.message[0]=='m' && original.message[4]==0xff);
    hsb_error_frame_release(frame);

    b=create(1); fake_sqlite.bind_fail_index=2; fake_sqlite.bind_rc=SQLITE_NOMEM;
    fake_sqlite.error_message="bind before finalize"; frame=NULL; r=prepare(b,&frame);
    CHECK(r.sqlite_rc==SQLITE_OK && r.bind_sqlite_rc==SQLITE_NOMEM && r.acknowledgement_event==9);
    CHECK(view(frame,HSB_ERROR_PRIMARY).capture_status==HSB_ERROR_NOT_CALLED);
    original=view(frame,HSB_ERROR_BIND);
    CHECK(original.capture_status==HSB_ERROR_CAPTURED && original.sqlite_extended_code==SQLITE_NOMEM);
    CHECK(original.message_bytes==20 && memcmp(original.message,"bind before finalize",20)==0);
    CHECK(view(frame,HSB_ERROR_CLEANUP).capture_status==HSB_ERROR_NOT_CALLED);
    finish(b); hsb_error_frame_release(frame);

    b=create(1); fake_sqlite.bind_fail_index=2; fake_sqlite.bind_rc=SQLITE_IOERR;
    fake_sqlite.block_bind_index=2; fake_sqlite.error_message="late bind error";
    work w={b,{0},NULL}; pthread_t thread;
    CHECK(pthread_create(&thread,NULL,prepare_worker,&w)==0); fake_sqlite_wait_blocked();
    hsb_expected cancel_expected=expected(b);
    CHECK(hsb_cancel(b,&cancel_expected,&r)==HSB_OK && r.state[13]==1 && !r.physical_slots_known);
    cancel_expected=hsb_expected_from_result(&r);
    CHECK(hsb_call(b,HSB_FINALIZE,0,&cancel_expected,&r)==HSB_BUSY && fake_sqlite.finalizes==0);
    fake_sqlite_release(); CHECK(pthread_join(thread,NULL)==0);
    CHECK(w.result.acknowledgement_event==9 && w.result.state[13]==1 && w.result.state[14]==0);
    original=view(w.frame,HSB_ERROR_BIND);
    CHECK(original.capture_status==HSB_ERROR_CAPTURED && original.message_bytes==15);
    CHECK(memcmp(original.message,"late bind error",15)==0);
    finish(b); hsb_error_frame_release(w.frame);

    b=create(1); frame=NULL; CHECK(prepare(b,&frame).acknowledgement_event==8);
    hsb_error_frame_release(frame); frame=NULL;
    unsigned char invalid_text[]={'a',0xff};
    fake_sqlite.step_rc=SQLITE_ROW; fake_sqlite.column_types[1]=SQLITE_TEXT;
    fake_sqlite.column_text[1]=invalid_text; fake_sqlite.column_bytes[1]=2;
    hsb_expected row_expected=expected(b); hsb_row *row=NULL;
    CHECK(hsb_step_reconcile_captured(b,&row_expected,&r,&row,&frame)==HSB_OK && r.acknowledgement_event==11);
    hsb_text_view raw_text; hsb_decode_error decode;
    CHECK(hsb_row_read_text_bytes(row,1,&raw_text,&decode)==HSB_DATA_OK && raw_text.bytes==2);
    hsb_text_view strict_text;
    CHECK(hsb_row_read_text(row,1,&strict_text,&decode)==HSB_DATA_INVALID_UTF8);
    CHECK(view(frame,HSB_ERROR_PRIMARY).capture_status==HSB_ERROR_NOT_CALLED);
    CHECK(fake_sqlite.error_code_reads==0 && fake_sqlite.error_message_reads==0);
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15); finish(b);
    CHECK(raw_text.data[0]=='a' && raw_text.data[1]==0xff);
    hsb_row_release(row); hsb_error_frame_release(frame);

    b=create(1); fake_sqlite.prepare_rc=SQLITE_ERROR;
    fake_sqlite.error_code_override=1; fake_sqlite.error_extended_code=0;
    frame=NULL; r=prepare(b,&frame);
    CHECK(r.acknowledgement_event==9 && view(frame,HSB_ERROR_PRIMARY).capture_status==HSB_ERROR_CODE_ZERO);
    CHECK(fake_sqlite.error_code_reads==1 && fake_sqlite.error_message_reads==0);
    finish(b); hsb_error_frame_release(frame);

    b=create(0); fake_sqlite.open_nonnull=0; fake_sqlite.open_rc=SQLITE_NOMEM;
    hsb_expected e=expected(b); frame=NULL;
    CHECK(hsb_call_captured(b,HSB_OPEN,0,&e,&r,&frame)==HSB_OK && r.acknowledgement_event==3);
    CHECK(view(frame,HSB_ERROR_PRIMARY).capture_status==HSB_ERROR_NO_CONNECTION);
    CHECK(fake_sqlite.error_code_reads==0 && fake_sqlite.error_message_reads==0 && hsb_destroy(b)==HSB_OK);
    hsb_error_frame_release(frame);

    b=create(1); fake_sqlite.commit_rc=SQLITE_IOERR; fake_sqlite.commit_auto=1;
    fake_sqlite.error_message="commit outcome not known";
    e=expected(b); frame=NULL;
    CHECK(hsb_call_captured(b,HSB_COMMIT,0,&e,&r,&frame)==HSB_OK && r.acknowledgement_event==25);
    original=view(frame,HSB_ERROR_PRIMARY); CHECK(original.capture_status==HSB_ERROR_CAPTURED);
    hsb_error_frame *disposal=NULL; e=expected(b);
    CHECK(hsb_dispose_quarantine_captured(b,&e,&r,&disposal)==HSB_OK && r.state[7]==5);
    CHECK(view(disposal,HSB_ERROR_DISPOSE_CLOSE).capture_status==HSB_ERROR_NOT_CALLED);
    CHECK(original.message_bytes==24 && memcmp(original.message,"commit outcome not known",24)==0);
    CHECK(hsb_destroy(b)==HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    hsb_error_frame_release(frame); hsb_error_frame_release(disposal);
    /* Unknown logical owner deliberately remains; no fabricated readback. */

    b=create(1); fake_sqlite.prepare_rc=SQLITE_ERROR;
    e=expected(b);
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,arguments,2,&e,&r)==HSB_OK);
    CHECK(fake_sqlite.error_code_reads==0 && fake_sqlite.error_message_reads==0);
    finish(b);
    puts("SQLITE_ERROR_POINT_CAPTURE_WITH_ACTUAL_HIA_FOREIGN_FACTS_ONLY_OK");
    return 0;
}
