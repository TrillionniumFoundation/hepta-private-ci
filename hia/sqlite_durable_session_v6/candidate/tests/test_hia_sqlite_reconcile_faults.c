/* Root-only actual linked HIA + deterministic foreign facts. No SQLite DB. */
#include "hia_sqlite_bridge.h"
#include "fake_sqlite_for_bridge.h"
#include <pthread.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"typed-fault line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static hsb_expected expected(hia_sqlite_bridge *b) {
    hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r);
}
static hsb_result call(hia_sqlite_bridge *b, enum hia_sqlite_bridge_call event) {
    hsb_expected e=expected(b); hsb_result r; CHECK(hsb_call(b,event,0,&e,&r)==HSB_OK); return r;
}
static hia_sqlite_bridge *create(void) {
    fake_sqlite_reset(); fake_sqlite.parameter_count=2; fake_sqlite.column_count=10;
    for (int i=0;i!=12;++i) fake_sqlite.column_types[i]=SQLITE_NULL;
    hia_sqlite_bridge *b=NULL;
    const char *path="/fixed-test-only.sqlite3";
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)path,strlen(path),&b)==HSB_OK);
    CHECK(call(b,HSB_OPEN).acknowledgement_event==2);
    CHECK(call(b,HSB_BEGIN).acknowledgement_event==5); return b;
}
static void finish(hia_sqlite_bridge *b) {
    call(b,HSB_ROLLBACK); call(b,HSB_CLOSE); CHECK(hsb_destroy(b)==HSB_OK);
}
static hsb_bind_value arguments[2] = {
    {HSB_BIND_TEXT,{(const unsigned char *)"lease",5},0}, {HSB_BIND_I64,{NULL,0},4097}
};
static hsb_result prepare(hia_sqlite_bridge *b) {
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,arguments,2,&e,&r)==HSB_OK); return r;
}
typedef struct { hia_sqlite_bridge *bridge; hsb_result result; int status; } work;
static void *prepare_worker(void *opaque) {
    work *w=opaque; hsb_expected e=expected(w->bridge);
    w->status=hsb_prepare_reconcile(w->bridge,HSB_RECONCILE_LOAD_LEASE_CHAIN,arguments,2,&e,&w->result);
    return NULL;
}
int main(void) {
    hia_sqlite_bridge *b=create();
    fake_sqlite.bind_fail_index=2; fake_sqlite.bind_rc=SQLITE_NOMEM;
    hsb_result r=prepare(b);
    CHECK(r.sqlite_rc==SQLITE_OK && r.bind_sqlite_rc==SQLITE_NOMEM);
    CHECK(r.data_status==HSB_DATA_BIND_FAILED && r.failed_bind_index==2);
    CHECK(r.acknowledgement_event==9 && !r.statement_slot_live);
    CHECK(fake_sqlite.bind_calls==2 && fake_sqlite.finalizes==1 && fake_sqlite.bound_integers[1]==4097);
    finish(b);

    b=create(); fake_sqlite.bind_fail_index=2; fake_sqlite.bind_rc=SQLITE_IOERR; fake_sqlite.bind_auto=1;
    r=prepare(b);
    CHECK(r.acknowledgement_event==25 && r.state[7]==5 && !r.statement_slot_live);
    hsb_expected e=expected(b);
    CHECK(hsb_dispose_quarantine(b,&e,&r)==HSB_OK);
    CHECK(fake_sqlite.finalizes==1 && r.state[7]==5);
    CHECK(hsb_destroy(b)==HSB_RESOURCES_OR_UNKNOWN_REMAIN);
    /* Preserve unresolved logical owner: no fabricated business readback. */

    b=create(); fake_sqlite.block_bind_index=2;
    work w={b,{0},-1}; pthread_t worker;
    CHECK(pthread_create(&worker,NULL,prepare_worker,&w)==0); fake_sqlite_wait_blocked();
    e=expected(b); CHECK(hsb_cancel(b,&e,&r)==HSB_OK);
    CHECK(r.state[13]==1 && r.state[14]!=0 && !r.physical_slots_known);
    e=hsb_expected_from_result(&r); CHECK(hsb_call(b,HSB_FINALIZE,0,&e,&r)==HSB_BUSY);
    CHECK(fake_sqlite.finalizes==0);
    fake_sqlite_release(); CHECK(pthread_join(worker,NULL)==0);
    CHECK(w.status==HSB_OK && w.result.acknowledgement_event==8 && w.result.state[13]==1 && w.result.state[14]==0);
    hsb_row *row=NULL; e=expected(b);
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_POLICY_REFUSED && fake_sqlite.steps==0 && row==NULL);
    call(b,HSB_FINALIZE); finish(b);

    b=create(); CHECK(prepare(b).acknowledgement_event==8);
    fake_sqlite.step_rc=SQLITE_ROW; fake_sqlite.value_dup_fail_call=3; e=expected(b); row=NULL;
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_OK);
    CHECK(r.sqlite_rc==SQLITE_ROW && r.acknowledgement_event==11);
    CHECK(r.data_status==HSB_DATA_VALUE_SNAPSHOT_FAILED && row==NULL);
    CHECK(fake_sqlite.value_dup_calls==3 && fake_sqlite.value_free_calls==2);
    call(b,HSB_FINALIZE); finish(b);

    b=create(); CHECK(prepare(b).acknowledgement_event==8);
    unsigned char text[]={'a',0,'b'}, invalid[]={'a',0xff}, incomplete[]={0xf0,0x9f};
    fake_sqlite.column_types[1]=SQLITE_TEXT; fake_sqlite.column_text[1]=text; fake_sqlite.column_bytes[1]=3;
    fake_sqlite.column_types[2]=SQLITE_TEXT; fake_sqlite.column_text[2]=invalid; fake_sqlite.column_bytes[2]=2;
    fake_sqlite.column_types[3]=SQLITE_BLOB;
    fake_sqlite.column_types[4]=SQLITE_INTEGER; fake_sqlite.column_integers[4]=INT64_MIN;
    fake_sqlite.column_types[5]=SQLITE_INTEGER; fake_sqlite.column_integers[5]=INT64_MAX;
    fake_sqlite.column_types[6]=SQLITE_TEXT; fake_sqlite.column_text[6]=incomplete; fake_sqlite.column_bytes[6]=2;
    fake_sqlite.step_rc=SQLITE_ROW; e=expected(b); row=NULL;
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_OK && r.data_status==HSB_DATA_OK);
    CHECK(row!=NULL && fake_sqlite.value_dup_calls==10 && fake_sqlite.value_free_calls==10);
    text[0]='z'; call(b,HSB_FINALIZE);
    int64_t integer=99; int is_null=-1; hsb_text_view view; hsb_decode_error error;
    CHECK(hsb_row_read_i64(row,0,&integer,&error)==HSB_DATA_OK && integer==0);
    CHECK(hsb_row_read_optional_i64(row,0,&is_null,&integer,&error)==HSB_DATA_OK && is_null==1);
    CHECK(hsb_row_read_text(row,0,&view,&error)==HSB_DATA_OK && view.bytes==0);
    CHECK(hsb_row_read_text(row,1,&view,&error)==HSB_DATA_OK && view.bytes==3);
    CHECK(view.data[0]=='a' && view.data[1]==0 && view.data[2]=='b');
    CHECK(hsb_row_read_text(row,3,&view,&error)==HSB_DATA_TYPE_MISMATCH);
    CHECK(hsb_row_read_text(row,2,&view,&error)==HSB_DATA_INVALID_UTF8 && error.utf8_valid_up_to==1 && error.utf8_error_bytes==1);
    CHECK(hsb_row_read_text(row,6,&view,&error)==HSB_DATA_INVALID_UTF8 && error.utf8_valid_up_to==0 && error.utf8_error_bytes==-1);
    CHECK(hsb_row_read_i64(row,4,&integer,&error)==HSB_DATA_OK && integer==INT64_MIN);
    CHECK(hsb_row_read_optional_i64(row,5,&is_null,&integer,&error)==HSB_DATA_OK && !is_null && integer==INT64_MAX);
    hsb_row_release(row); finish(b);

    b=create(); fake_sqlite.parameter_count=1; r=prepare(b);
    CHECK(r.data_status==HSB_DATA_SQL_SHAPE && r.acknowledgement_event==9);
    CHECK(fake_sqlite.bind_calls==0 && fake_sqlite.finalizes==1); finish(b);

    b=create(); e=expected(b); e.owner++;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,NULL,0,&e,&r)==HSB_POLICY_REFUSED);
    CHECK(r.semantic_code==1 && fake_sqlite.prepares==0);
    e=expected(b); hsb_bind_value bad[2]={arguments[0],arguments[1]}; bad[1].integer=4096;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,bad,2,&e,&r)==HSB_ARGUMENT && fake_sqlite.prepares==0);
    finish(b);

    b=create(); e=expected(b); hsb_bind_value empty[2]={arguments[0],arguments[1]}; empty[0].text.data=NULL; empty[0].text.bytes=0;
    CHECK(hsb_prepare_reconcile(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,empty,2,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==8 && fake_sqlite.bound_kinds[0]==SQLITE_TEXT && fake_sqlite.bound_text_bytes[0]==0);
    call(b,HSB_FINALIZE); finish(b);
    puts("FIXED_RECONCILE_DATA_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK");
    return 0;
}
