/* Fresh database only. Compare the actual provider's same missing-table error
 * with the detached bridge snapshot; no SQLx execution or writer qualification.
 */
#include "hia_sqlite_error_capture.h"
#include <fcntl.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"error-real line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
static const char original_query[]=
    "SELECT lease_sequence, owner_agent_id, generation, fencing_token,\n"
    "                state, authority_epoch, owner_epoch,\n"
    "                lease_expires_at_unix_seconds, previous_sha256, lease_sha256\n"
    "         FROM cognitive_local_leases\n"
    "         WHERE lease_id = ?\n"
    "         ORDER BY lease_sequence\n"
    "         LIMIT ?";
static hsb_expected expected(hia_sqlite_bridge *b) {
    hsb_result r; CHECK(hsb_snapshot(b,&r)==HSB_OK); return hsb_expected_from_result(&r);
}
static hsb_result call(hia_sqlite_bridge *b,enum hia_sqlite_bridge_call action) {
    hsb_expected e=expected(b); hsb_result r; CHECK(hsb_call(b,action,0,&e,&r)==HSB_OK); return r;
}
int main(int argc,char **argv) {
    CHECK(argc==2 && argv[1][0]=='/');
    int fd=open(argv[1],O_WRONLY|O_CREAT|O_EXCL,0600); CHECK(fd>=0 && close(fd)==0);
    sqlite3 *reference=NULL; sqlite3_stmt *statement=NULL;
    CHECK(sqlite3_open_v2(argv[1],&reference,SQLITE_OPEN_READWRITE|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    CHECK(sqlite3_exec(reference,"BEGIN IMMEDIATE",NULL,NULL,NULL)==SQLITE_OK);
    const char *tail=NULL;
    int original_rc=sqlite3_prepare_v2(reference,original_query,(int)sizeof(original_query),&statement,&tail);
    CHECK(original_rc==SQLITE_ERROR);
    int original_extended=sqlite3_extended_errcode(reference);
    const char *borrowed_message=sqlite3_errmsg(reference);
    CHECK(borrowed_message!=NULL);
    size_t original_bytes=strlen(borrowed_message);
    unsigned char *original_message=malloc(original_bytes==0?1:original_bytes);
    CHECK(original_message!=NULL);
    memcpy(original_message,borrowed_message,original_bytes);
    if (statement!=NULL) CHECK(sqlite3_finalize(statement)==SQLITE_OK);
    CHECK(sqlite3_exec(reference,"ROLLBACK",NULL,NULL,NULL)==SQLITE_OK);
    CHECK(sqlite3_close(reference)==SQLITE_OK);

    hia_sqlite_bridge *bridge=NULL;
    CHECK(hsb_create_reconcile(41,73,(const unsigned char *)argv[1],strlen(argv[1]),&bridge)==HSB_OK);
    CHECK(call(bridge,HSB_OPEN).acknowledgement_event==2 && call(bridge,HSB_BEGIN).acknowledgement_event==5);
    hsb_bind_value binds[2]={
        {HSB_BIND_TEXT,{(const unsigned char *)"lease",5},0}, {HSB_BIND_I64,{NULL,0},4097}
    };
    hsb_expected e=expected(bridge); hsb_result r; hsb_error_frame *frame=NULL;
    CHECK(hsb_prepare_reconcile_captured(bridge,HSB_RECONCILE_LOAD_LEASE_CHAIN,binds,2,&e,&r,&frame)==HSB_OK);
    CHECK(r.acknowledgement_event==9 && r.sqlite_rc==original_rc);
    hsb_error_view snapshot;
    CHECK(hsb_error_frame_read(frame,HSB_ERROR_PRIMARY,&snapshot)==HSB_OK);
    CHECK(snapshot.capture_status==HSB_ERROR_CAPTURED);
    CHECK(snapshot.sqlite_return_code==original_rc && snapshot.sqlite_extended_code==original_extended);
    CHECK(snapshot.message_bytes==original_bytes && memcmp(snapshot.message,original_message,original_bytes)==0);
    CHECK(call(bridge,HSB_ROLLBACK).acknowledgement_event==22);
    CHECK(call(bridge,HSB_CLOSE).acknowledgement_event==24 && hsb_destroy(bridge)==HSB_OK);
    CHECK(snapshot.message_bytes==original_bytes && memcmp(snapshot.message,original_message,original_bytes)==0);
    hsb_error_frame_release(frame); free(original_message);
    puts("ACTUAL_SQLITE_ERROR_POINT_SNAPSHOT_WITH_ACTUAL_HIA_ONLY_OK");
    return 0;
}
