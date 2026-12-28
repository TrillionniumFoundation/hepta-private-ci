/* Root-only actual provider + actual HIA data transport. Synthetic rows are
 * deliberately not valid business digests; this is NOT a full writer proof.
 */
#include "hia_sqlite_bridge.h"
#include <fcntl.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"typed-real line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static hsb_bind_value text(const char *s) { hsb_bind_value v={HSB_BIND_TEXT,{(const unsigned char *)s,strlen(s)},0}; return v; }
static hsb_bind_value integer(int64_t n) { hsb_bind_value v={HSB_BIND_I64,{NULL,0},n}; return v; }
static hsb_expected expected(hia_sqlite_bridge *b) { hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r); }
static hsb_result call(hia_sqlite_bridge *b, enum hia_sqlite_bridge_call action) {
    hsb_expected e=expected(b); hsb_result r; CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
static void prepare(hia_sqlite_bridge *b, enum hsb_reconcile_statement_id id, const hsb_bind_value *v, size_t n) {
    hsb_expected e=expected(b); hsb_result r;
    CHECK(hsb_prepare_reconcile(b,id,v,n,&e,&r)==HSB_OK);
    CHECK(r.acknowledgement_event==8 && r.sqlite_rc==SQLITE_OK && r.bind_sqlite_rc==SQLITE_OK && r.data_status==HSB_DATA_OK);
}
static hsb_row *step(hia_sqlite_bridge *b) {
    hsb_expected e=expected(b); hsb_result r; hsb_row *row=NULL;
    CHECK(hsb_step_reconcile(b,&e,&r,&row)==HSB_OK && r.data_status==HSB_DATA_OK);
    CHECK((r.sqlite_rc==SQLITE_ROW && r.acknowledgement_event==11 && row!=NULL)
          || (r.sqlite_rc==SQLITE_DONE && r.acknowledgement_event==12 && row==NULL));
    return row;
}
static void text_equals(const hsb_row *row,size_t index,const char *s) {
    hsb_text_view v; hsb_decode_error e; CHECK(hsb_row_read_text(row,index,&v,&e)==HSB_DATA_OK);
    CHECK(v.bytes==strlen(s) && memcmp(v.data,s,v.bytes)==0);
}
static size_t drain(hia_sqlite_bridge *b) {
    size_t count=0; hsb_row *row;
    while ((row=step(b))!=NULL) { ++count; hsb_row_release(row); }
    CHECK(call(b,HSB_FINALIZE).acknowledgement_event==15); return count;
}
static void setup(sqlite3 *db) {
    const char *ddl=
      "CREATE TABLE cognitive_local_leases(lease_id TEXT,lease_sequence INTEGER,owner_agent_id TEXT,generation INTEGER,fencing_token TEXT,state TEXT,authority_epoch INTEGER,owner_epoch INTEGER,lease_expires_at_unix_seconds INTEGER,previous_sha256 TEXT,lease_sha256 TEXT);"
      "CREATE TABLE cognitive_local_events(lease_id TEXT,event_sequence INTEGER,event_id TEXT,occurrence_key TEXT,owner_agent_id TEXT,generation INTEGER,fencing_token TEXT,event_kind TEXT,payload_json TEXT,payload_sha256 TEXT,previous_sha256 TEXT,event_sha256 TEXT,recorded_at_unix_seconds INTEGER);"
      "CREATE TABLE cognitive_local_outbox(lease_id TEXT,outbox_sequence INTEGER,outbox_id TEXT,event_id TEXT,occurrence_key TEXT,owner_agent_id TEXT,generation INTEGER,fencing_token TEXT,topic TEXT,payload_json TEXT,payload_sha256 TEXT,previous_sha256 TEXT,outbox_sha256 TEXT);"
      "INSERT INTO cognitive_local_leases VALUES('main',1,'owner',1,'fence','released',NULL,0,-1,'previous','lease-head');"
      "INSERT INTO cognitive_local_events VALUES('main',1,'event1','occ','owner',1,'fence','admitted','{}','payload','previous','event-head1',1);"
      "INSERT INTO cognitive_local_events VALUES('main',2,'event2','occ','owner',1,'fence','indeterminate','{}','payload','event-head1','event-head2',2);"
      "INSERT INTO cognitive_local_outbox VALUES('main',1,'outbox1','event1','occ','owner',1,'fence','topic','{}','payload','previous','outbox-head');"
      "INSERT INTO cognitive_local_events VALUES('codec',-9223372036854775808,CAST(X'610062' AS TEXT),'occ',NULL,NULL,X'61','admitted',CAST(X'61FF' AS TEXT),'payload','previous','event-head',0);";
    CHECK(sqlite3_exec(db,ddl,NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_exec(db,"BEGIN IMMEDIATE",NULL,NULL,NULL)==SQLITE_OK);
    sqlite3_stmt *leases=NULL,*events=NULL;
    CHECK(sqlite3_prepare_v2(db,"INSERT INTO cognitive_local_leases VALUES('long',?,'owner',1,'fence','active',NULL,NULL,NULL,'p','h')",-1,&leases,NULL)==SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db,"INSERT INTO cognitive_local_events VALUES('long',?,'event','occ','owner',1,'fence','indeterminate','{}','p','p','h',0)",-1,&events,NULL)==SQLITE_OK);
    for (int64_t i=1;i<=4100;++i) {
        CHECK(sqlite3_bind_int64(leases,1,i)==SQLITE_OK && sqlite3_step(leases)==SQLITE_DONE && sqlite3_reset(leases)==SQLITE_OK);
        CHECK(sqlite3_bind_int64(events,1,i)==SQLITE_OK && sqlite3_step(events)==SQLITE_DONE && sqlite3_reset(events)==SQLITE_OK);
    }
    CHECK(sqlite3_finalize(leases)==SQLITE_OK && sqlite3_finalize(events)==SQLITE_OK);
    CHECK(sqlite3_exec(db,"COMMIT",NULL,NULL,NULL)==SQLITE_OK);
}
int main(int argc,char **argv) {
    CHECK(argc==2 && argv[1][0]=='/');
    int fd=open(argv[1],O_WRONLY|O_CREAT|O_EXCL,0600); CHECK(fd>=0 && close(fd)==0);
    sqlite3 *db=NULL; CHECK(sqlite3_open_v2(argv[1],&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    setup(db); CHECK(sqlite3_close(db)==SQLITE_OK);
    hia_sqlite_bridge *b=NULL;
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)argv[1],strlen(argv[1]),&b)==HSB_OK);
    CHECK(call(b,HSB_OPEN).acknowledgement_event==2 && call(b,HSB_BEGIN).acknowledgement_event==5);
    hsb_bind_value lease[2]={text("main"),integer(4097)}, pair[2]={text("main"),text("occ")};
    prepare(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,lease,2);
    hsb_row *row=step(b); CHECK(row!=NULL && hsb_row_column_count(row)==10);
    CHECK(step(b)==NULL); call(b,HSB_FINALIZE); /* Detached values survive next step/finalize. */
    int is_null=-1; int64_t n=99; hsb_decode_error error;
    CHECK(hsb_row_read_optional_i64(row,5,&is_null,&n,&error)==HSB_DATA_OK && is_null==1);
    CHECK(hsb_row_read_optional_i64(row,6,&is_null,&n,&error)==HSB_DATA_OK && !is_null && n==0);
    CHECK(hsb_row_read_optional_i64(row,7,&is_null,&n,&error)==HSB_DATA_OK && !is_null && n==-1);
    text_equals(row,4,"released"); hsb_row_release(row);

    prepare(b,HSB_RECONCILE_FIND_ADMISSION,pair,2); row=step(b); CHECK(row!=NULL);
    text_equals(row,6,"admitted"); hsb_row_release(row); CHECK(drain(b)==0);
    prepare(b,HSB_RECONCILE_FIND_OUTBOX,pair,2); row=step(b); CHECK(row!=NULL);
    text_equals(row,1,"outbox1"); hsb_row_release(row); CHECK(drain(b)==0);
    prepare(b,HSB_RECONCILE_CURRENT_OUTCOME,pair,2); CHECK(drain(b)==2);
    prepare(b,HSB_RECONCILE_LATEST_OCCURRENCE_EVENT,pair,2); row=step(b); CHECK(row!=NULL);
    text_equals(row,1,"event2"); hsb_row_release(row); CHECK(drain(b)==0);
    hsb_bind_value fence[3]={text("main"),integer(1),text("fence")};
    prepare(b,HSB_RECONCILE_LEASE_FENCE_IS_TERMINAL,fence,3); row=step(b); CHECK(row!=NULL);
    text_equals(row,0,"released"); hsb_row_release(row); CHECK(drain(b)==0);

    hsb_bind_value insert[13]={text("main"),integer(3),text("event3"),text("occ"),text("owner"),integer(INT64_MAX),text("fence"),text("reconcile_committed"),text("retained result"),text("payload3"),text("event-head2"),text("event-head3"),integer(42)};
    prepare(b,HSB_RECONCILE_INSERT_EVENT,insert,13); CHECK(drain(b)==0);
    hsb_bind_value transition[3]={text("main"),text("occ"),text("reconcile_committed")};
    prepare(b,HSB_RECONCILE_FIND_TRANSITION,transition,3); row=step(b); CHECK(row!=NULL);
    CHECK(hsb_row_read_i64(row,4,&n,&error)==HSB_DATA_OK && n==INT64_MAX);
    text_equals(row,7,"retained result"); hsb_row_release(row); CHECK(drain(b)==0);
    prepare(b,HSB_RECONCILE_NEXT_EVENT_SEQUENCE,lease,1); row=step(b); CHECK(row!=NULL);
    CHECK(hsb_row_read_i64(row,0,&n,&error)==HSB_DATA_OK && n==3); hsb_row_release(row); CHECK(drain(b)==0);
    prepare(b,HSB_RECONCILE_EVENT_HEAD,lease,1); row=step(b); CHECK(row!=NULL);
    text_equals(row,0,"event-head3"); hsb_row_release(row); CHECK(drain(b)==0);

    hsb_bind_value empty=text("missing");
    prepare(b,HSB_RECONCILE_NEXT_EVENT_SEQUENCE,&empty,1); row=step(b); CHECK(row!=NULL);
    CHECK(hsb_row_read_optional_i64(row,0,&is_null,&n,&error)==HSB_DATA_OK && is_null==1);
    CHECK(hsb_row_read_i64(row,0,&n,&error)==HSB_DATA_OK && n==0);
    text_equals(row,0,""); hsb_row_release(row); CHECK(drain(b)==0);

    hsb_bind_value codec[2]={text("codec"),text("occ")};
    prepare(b,HSB_RECONCILE_FIND_ADMISSION,codec,2); row=step(b); CHECK(row!=NULL);
    CHECK(hsb_row_read_i64(row,0,&n,&error)==HSB_DATA_OK && n==INT64_MIN);
    text_equals(row,3,""); CHECK(hsb_row_read_i64(row,4,&n,&error)==HSB_DATA_OK && n==0);
    hsb_text_view view; CHECK(hsb_row_read_text(row,1,&view,&error)==HSB_DATA_OK && view.bytes==3);
    CHECK(view.data[0]=='a' && view.data[1]==0 && view.data[2]=='b');
    CHECK(hsb_row_read_text(row,5,&view,&error)==HSB_DATA_TYPE_MISMATCH);
    CHECK(hsb_row_read_text(row,7,&view,&error)==HSB_DATA_INVALID_UTF8 && error.utf8_valid_up_to==1 && error.utf8_error_bytes==1);
    hsb_row_release(row); CHECK(drain(b)==0);

    hsb_bind_value long_lease[2]={text("long"),integer(4097)},long_pair[2]={text("long"),text("occ")};
    prepare(b,HSB_RECONCILE_LOAD_LEASE_CHAIN,long_lease,2); CHECK(drain(b)==4097);
    prepare(b,HSB_RECONCILE_CURRENT_OUTCOME,long_pair,2); CHECK(drain(b)==4100);
    CHECK(call(b,HSB_COMMIT).acknowledgement_event==18);
    CHECK(call(b,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(b)==HSB_OK);
    puts("ACTUAL_SQLITE_FIXED_RECONCILE_DATA_WITH_ACTUAL_HIA_ONLY_OK");
    return 0;
}
