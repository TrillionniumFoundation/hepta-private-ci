#include "sqlite_owned_v7.h"
#include "sqlite3.h"
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* Qualification-only wrappers. All SQL results come from real SQLite.
 * These functions are never linked into the delivered .so. */
int __real_sqlite3_exec(sqlite3 *,const char *,int (*)(void *,int,char **,char **),void *,char **);
int __real_sqlite3_close(sqlite3 *);
static int close_obstruction;
static sqlite3_stmt *obstructing_statement;
int __wrap_sqlite3_close(sqlite3 *db) {
    if (close_obstruction) {
        close_obstruction=0;
        int rc=sqlite3_prepare_v2(db,"SELECT 1",-1,&obstructing_statement,NULL);
        if (rc!=SQLITE_OK) abort();
    }
    return __real_sqlite3_close(db);
}
static pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
static int barrier_state,commit_barrier,readonly_begin;
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"CHECK failed: %s at %s:%d\n",#x,__FILE__,__LINE__); abort(); } } while (0)

static void wait_for_cancel(void) {
    CHECK(pthread_mutex_lock(&mutex)==0);barrier_state=1;
    CHECK(pthread_cond_broadcast(&condition)==0);
    while (barrier_state!=2) CHECK(pthread_cond_wait(&condition,&mutex)==0);
    CHECK(pthread_mutex_unlock(&mutex)==0);
}
int __wrap_sqlite3_exec(sqlite3 *db,const char *sql,int (*callback)(void *,int,char **,char **),void *argument,char **error) {
    if (readonly_begin && !strcmp(sql,"BEGIN IMMEDIATE")) {
        readonly_begin=0;
        CHECK(__real_sqlite3_exec(db,"PRAGMA query_only=ON",NULL,NULL,NULL)==SQLITE_OK);
    }
    if (commit_barrier==1 && !strcmp(sql,"COMMIT")) wait_for_cancel();
    int rc=__real_sqlite3_exec(db,sql,callback,argument,error);
    if (commit_barrier==2 && !strcmp(sql,"COMMIT")) wait_for_cancel();
    return rc;
}
static void *cancel_at_barrier(void *argument) {
    CHECK(pthread_mutex_lock(&mutex)==0);
    while (barrier_state!=1) CHECK(pthread_cond_wait(&condition,&mutex)==0);
    hso7_cancel_request(argument);barrier_state=2;
    CHECK(pthread_cond_broadcast(&condition)==0);CHECK(pthread_mutex_unlock(&mutex)==0);
    return NULL;
}
static const char *schema,*database;
static hso7_session *session;
static hso7_cancel *cancel;
static hso7_effect *held[128];
static size_t held_count;
static unsigned calls;
static void exec(sqlite3 *db,const char *sql) {
    char *message=NULL;int rc=__real_sqlite3_exec(db,sql,NULL,NULL,&message);
    if (rc!=SQLITE_OK) fprintf(stderr,"fixture SQL rc=%d: %s\n",rc,message?message:"");
    sqlite3_free(message);CHECK(rc==SQLITE_OK);
}
static void migration(sqlite3 *db,const char *path) {
    FILE *file=fopen(path,"rb");CHECK(file!=NULL);CHECK(fseek(file,0,SEEK_END)==0);
    long size=ftell(file);CHECK(size>=0);CHECK(fseek(file,0,SEEK_SET)==0);
    char *data=malloc((size_t)size+1);CHECK(data!=NULL);
    CHECK(fread(data,1,(size_t)size,file)==(size_t)size);CHECK(fclose(file)==0);
    data[size]=0;exec(db,data);free(data);
}
static sqlite3 *connect(void) {
    sqlite3 *db=NULL;
    CHECK(sqlite3_open_v2(database,&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    return db;
}
static void fixture(int trigger) {
    sqlite3 *db=NULL;
    CHECK(sqlite3_open_v2(database,&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE|SQLITE_OPEN_FULLMUTEX,NULL)==SQLITE_OK);
    migration(db,schema);
    if (trigger) exec(db,"CREATE TRIGGER v7_actual_rollback BEFORE INSERT ON cognitive_local_events BEGIN SELECT RAISE(ROLLBACK, 'v7 actual rollback fault'); END");
    CHECK(sqlite3_close(db)==SQLITE_OK);
}
static int rows(void) {
    sqlite3 *db=connect();sqlite3_stmt *query=NULL;
    CHECK(sqlite3_prepare_v2(db,"SELECT count(*) FROM cognitive_local_events",-1,&query,NULL)==SQLITE_OK);
    CHECK(sqlite3_step(query)==SQLITE_ROW);int result=sqlite3_column_int(query,0);
    CHECK(sqlite3_step(query)==SQLITE_DONE);CHECK(sqlite3_finalize(query)==SQLITE_OK);
    CHECK(sqlite3_close(db)==SQLITE_OK);return result;
}
static hso7_expected expected(void) {
    hso7_expected result;CHECK(hso7_expected_now(session,&result)==HSO7_OK);return result;
}
static hso7_snapshot remember(hso7_effect *effect,int rc,int wanted) {
    CHECK(effect!=NULL && held_count<128);held[held_count++]=effect;++calls;
    hso7_snapshot snapshot;CHECK(hso7_effect_read(effect,&snapshot)==HSO7_OK);
    CHECK(rc==wanted && snapshot.status==wanted);CHECK(snapshot.abi_version==7);return snapshot;
}
static void open_owner(void) {
    uint64_t owner[2]={11,12},identity[2]={21,22};
    CHECK(hso7_create((const unsigned char *)database,strlen(database),owner,identity,&session)==HSO7_OK);
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_open(session,&e,&effect);hso7_snapshot s=remember(effect,rc,HSO7_OK);
    CHECK(s.sqlite_rc==SQLITE_OK && s.connection_live && s.policy_initialized);
    CHECK(s.busy_timeout_ms==5000 && s.policy[2]==0 && s.policy[18]==1);
    CHECK(hso7_cancel_create(&cancel)==HSO7_OK);
}
static hso7_snapshot begin(uint64_t operation,int wanted) {
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_begin(session,&e,operation,0,cancel,&effect);return remember(effect,rc,wanted);
}
static hso7_snapshot finish(uint64_t kind,uint64_t code) {
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_finish(session,&e,kind,code,&effect);return remember(effect,rc,HSO7_OK);
}
static hso7_snapshot acknowledge(void) {
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_acknowledge(session,&e,&effect);return remember(effect,rc,HSO7_OK);
}
static hso7_snapshot close_owner(void) {
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_close(session,&e,&effect);return remember(effect,rc,HSO7_OK);
}
static hso7_bind text(const char *s) {return (hso7_bind){1,(const unsigned char *)s,strlen(s),0};}
static hso7_bind integer(int64_t n) {return (hso7_bind){2,NULL,0,n};}
static hso7_snapshot insert_event(int repeat_step) {
    const char *hash="0000000000000000000000000000000000000000000000000000000000000000";
    hso7_bind bindings[]={text("L"),integer(1),text("E1"),text("O1"),
        text("00000000-0000-0000-0000-000000000001"),integer(1),text("fence1"),
        text("admitted"),text("{}"),text(hash),text(hash),text(hash),integer(1)};
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_prepare(session,&e,10,bindings,13,&effect);
    hso7_snapshot p=remember(effect,rc,HSO7_OK);CHECK(p.sqlite_rc==SQLITE_OK);
    e=expected();effect=NULL;hso7_row *row=NULL;
    rc=hso7_step(session,&e,&effect,&row);hso7_snapshot s=remember(effect,rc,HSO7_OK);CHECK(row==NULL);
    if (repeat_step && s.sqlite_rc==SQLITE_DONE) {
        CHECK(s.changes==1 && s.last_insert_rowid>0);
        e=expected();effect=NULL;rc=hso7_step(session,&e,&effect,&row);
        hso7_snapshot denied=remember(effect,rc,HSO7_DENIED);CHECK(!denied.entered && row==NULL);
    }
    e=expected();effect=NULL;rc=hso7_finalize(session,&e,&effect);
    CHECK(!remember(effect,rc,HSO7_OK).statement_live);return s;
}
static void assert_result(hso7_snapshot s,uint64_t outcome,int fenced) {
    CHECK(s.policy[10]==1 && s.policy[11]==outcome && s.policy[7]==(uint64_t)fenced);
    CHECK(!s.transaction_active && !s.statement_live);
}
static void success_and_delivery(void) {
    fixture(0);open_owner();CHECK(begin(1,HSO7_OK).transaction_active);
    CHECK(insert_event(1).sqlite_rc==SQLITE_DONE);
    hso7_snapshot s=finish(0,0);assert_result(s,1,0);CHECK(rows()==1);
    CHECK(s.transitions==1);hso7_transition t;
    CHECK(hso7_effect_transition(held[held_count-1],0,&t)==HSO7_OK);
    CHECK(t.action==4 && t.sqlite_rc==SQLITE_OK && !t.transaction_active_after);
    CHECK(begin(2,HSO7_DENIED).policy[18]==0);CHECK(acknowledge().policy[18]==1);
    hso7_cancel_release(cancel);CHECK(hso7_cancel_create(&cancel)==HSO7_OK);
    CHECK(begin(2,HSO7_OK).transaction_active);assert_result(finish(3,77),2,0);acknowledge();
    CHECK(!close_owner().connection_live);CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
    CHECK(rows()==1);
}
static void body_rollback(void) {
    fixture(0);open_owner();begin(1,HSO7_OK);CHECK(insert_event(0).sqlite_rc==SQLITE_DONE);
    hso7_snapshot s=finish(3,12345);assert_result(s,2,0);
    CHECK(s.policy[12]==3 && s.policy[13]==12345 && rows()==0);
    acknowledge();close_owner();CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
}
static void cancel_body(void) {
    fixture(0);open_owner();begin(1,HSO7_OK);CHECK(insert_event(0).sqlite_rc==SQLITE_DONE);
    hso7_cancel_request(cancel);hso7_snapshot s=finish(0,0);assert_result(s,4,1);
    CHECK(rows()==0 && !begin(2,HSO7_DENIED).entered);
    close_owner();CHECK(hso7_destroy(session)==HSO7_RETAINED);acknowledge();
    CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
}
static void cancel_commit(int after) {
    fixture(0);open_owner();begin(1,HSO7_OK);CHECK(insert_event(0).sqlite_rc==SQLITE_DONE);
    commit_barrier=after?2:1;pthread_t thread;
    CHECK(pthread_create(&thread,NULL,cancel_at_barrier,cancel)==0);
    hso7_snapshot s=finish(0,0);CHECK(pthread_join(thread,NULL)==0);commit_barrier=0;
    assert_result(s,after?1:5,1);CHECK(rows()==(after?1:0));
    CHECK(s.transitions==1);hso7_transition t;
    CHECK(hso7_effect_transition(held[held_count-1],0,&t)==HSO7_OK && t.action==4);
    CHECK(after?t.sqlite_rc==SQLITE_OK:t.sqlite_rc==SQLITE_CONSTRAINT_COMMITHOOK);
    CHECK(!close_owner().connection_live);CHECK(hso7_destroy(session)==HSO7_RETAINED);
    acknowledge();CHECK(hso7_destroy(session)==(after?HSO7_OK:HSO7_RETAINED));
    if (after) session=NULL;
}
static void cancel_after_result(void) {
    fixture(0);open_owner();begin(1,HSO7_OK);insert_event(0);assert_result(finish(0,0),1,0);
    hso7_cancel_request(cancel);hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_observe(session,&e,&effect);assert_result(remember(effect,rc,HSO7_OK),1,1);
    CHECK(!begin(2,HSO7_DENIED).entered && rows()==1);
    close_owner();CHECK(hso7_destroy(session)==HSO7_RETAINED);assert_result(acknowledge(),1,1);
    CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
}
static void close_during_body(void) {
    fixture(0);open_owner();begin(1,HSO7_OK);insert_event(0);
    hso7_snapshot pending=close_owner();CHECK(pending.connection_live && pending.transaction_active);
    CHECK(pending.policy[8]==1 && pending.transitions==0);
    hso7_snapshot done=finish(0,0);assert_result(done,1,0);
    CHECK(!done.connection_live && done.transitions==2 && rows()==1);
    hso7_transition first,last;
    CHECK(hso7_effect_transition(held[held_count-1],0,&first)==HSO7_OK && first.action==4);
    CHECK(hso7_effect_transition(held[held_count-1],1,&last)==HSO7_OK && last.action==6);
    CHECK(hso7_destroy(session)==HSO7_RETAINED);acknowledge();
    CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
}
static void busy_then_retry(void) {
    fixture(0);open_owner();sqlite3 *other=connect();exec(other,"BEGIN IMMEDIATE");
    hso7_snapshot busy=begin(1,HSO7_OK);assert_result(busy,3,0);CHECK(busy.sqlite_rc==SQLITE_BUSY);
    exec(other,"ROLLBACK");CHECK(sqlite3_close(other)==SQLITE_OK);CHECK(rows()==0);
    acknowledge();hso7_cancel_release(cancel);CHECK(hso7_cancel_create(&cancel)==HSO7_OK);
    CHECK(begin(2,HSO7_OK).transaction_active);insert_event(0);assert_result(finish(0,0),1,0);
    acknowledge();close_owner();CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;CHECK(rows()==1);
}
static void readonly_begin_stays_fenced(void) {
    fixture(0);open_owner();readonly_begin=1;hso7_snapshot s=begin(1,HSO7_OK);
    CHECK(s.sqlite_rc==SQLITE_READONLY);assert_result(s,5,1);
    CHECK(!begin(2,HSO7_DENIED).entered && rows()==0);
    CHECK(!close_owner().connection_live);acknowledge();CHECK(hso7_destroy(session)==HSO7_RETAINED);
}
static void real_rollback_failure(void) {
    fixture(1);open_owner();begin(1,HSO7_OK);
    hso7_snapshot step=insert_event(0);CHECK(step.sqlite_rc==SQLITE_CONSTRAINT_TRIGGER);
    hso7_error_view original;CHECK(hso7_effect_error(held[held_count-2],HSO7_PRIMARY,&original)==HSO7_OK);
    CHECK(original.capture_status==1 && original.message_bytes==24);
    CHECK(memcmp(original.message,"v7 actual rollback fault",24)==0);
    hso7_snapshot done=finish(1,(uint64_t)step.sqlite_rc);assert_result(done,5,1);
    CHECK(done.policy[12]==1 && done.policy[13]==SQLITE_CONSTRAINT_TRIGGER);
    CHECK(done.policy[14]==1 && done.policy[15]==SQLITE_ERROR && !done.connection_live);
    CHECK(done.transitions==2 && rows()==0);
    hso7_error_view rollback;CHECK(hso7_effect_error(held[held_count-1],HSO7_ROLLBACK,&rollback)==HSO7_OK);
    CHECK(rollback.capture_status==1 && rollback.returned==SQLITE_ERROR && rollback.message_bytes>0);
    CHECK(hso7_destroy(session)==HSO7_RETAINED);
}
static void stale_request(void) {
    fixture(0);open_owner();hso7_expected stale=expected();begin(1,HSO7_OK);
    hso7_expected before=expected();hso7_effect *effect=NULL;
    int rc=hso7_close(session,&stale,&effect);hso7_snapshot s=remember(effect,rc,HSO7_STALE);
    CHECK(!s.entered && s.transaction_active && s.revision==before.revision);
    finish(3,44);acknowledge();close_owner();CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
}
static void close_failure_preserves_commit(void) {
    fixture(0);open_owner();begin(1,HSO7_OK);insert_event(0);assert_result(finish(0,0),1,0);
    acknowledge();close_obstruction=1;hso7_snapshot s=close_owner();
    assert_result(s,1,1);CHECK(s.policy[2]==5 && s.connection_live && s.transitions==1);
    CHECK(s.policy[16]==1 && s.policy[17]==SQLITE_BUSY && rows()==1);
    hso7_error_view error;CHECK(hso7_effect_error(held[held_count-1],HSO7_CLOSE_ERROR,&error)==HSO7_OK);
    CHECK(error.capture_status==1 && error.returned==SQLITE_BUSY && error.message_bytes>0);
    hso7_snapshot repeated=close_owner();CHECK(repeated.transitions==0 && repeated.connection_live);
    CHECK(repeated.policy[17]==SQLITE_BUSY && hso7_destroy(session)==HSO7_RETAINED);
    CHECK(obstructing_statement!=NULL);
}
static void three_error_chain(void) {
    fixture(1);open_owner();begin(1,HSO7_OK);
    CHECK(insert_event(0).sqlite_rc==SQLITE_CONSTRAINT_TRIGGER);close_obstruction=1;
    hso7_snapshot s=finish(1,SQLITE_CONSTRAINT_TRIGGER);
    CHECK(s.policy[12]==1 && s.policy[13]==SQLITE_CONSTRAINT_TRIGGER);
    CHECK(s.policy[14]==1 && s.policy[15]==SQLITE_ERROR);
    CHECK(s.policy[16]==1 && s.policy[17]==SQLITE_BUSY);
    CHECK(s.policy[2]==5 && s.policy[7]==1 && s.policy[11]==5 && s.policy[10]==0);
    CHECK(s.connection_live && !s.transaction_active && s.transitions==2 && rows()==0);
    hso7_error_view rollback,close_error;
    CHECK(hso7_effect_error(held[held_count-1],HSO7_ROLLBACK,&rollback)==HSO7_OK);
    CHECK(hso7_effect_error(held[held_count-1],HSO7_CLOSE_ERROR,&close_error)==HSO7_OK);
    CHECK(rollback.capture_status==1 && rollback.returned==SQLITE_ERROR);
    CHECK(close_error.capture_status==1 && close_error.returned==SQLITE_BUSY);
    hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_acknowledge(session,&e,&effect);remember(effect,rc,HSO7_DENIED);
    CHECK(hso7_destroy(session)==HSO7_RETAINED && obstructing_statement!=NULL);
}
static void detached_storage_classes(void) {
    sqlite3 *db=NULL;
    CHECK(sqlite3_open_v2(database,&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,NULL)==SQLITE_OK);
    exec(db,"CREATE TABLE cognitive_local_leases(lease_id,lease_sequence,owner_agent_id,generation,fencing_token,state,authority_epoch,owner_epoch,lease_expires_at_unix_seconds,previous_sha256,lease_sha256)");
    sqlite3_stmt *insert=NULL;
    CHECK(sqlite3_prepare_v2(db,"INSERT INTO cognitive_local_leases VALUES('L',1,'owner',9223372036854775807,?,?,NULL,1.5,-9223372036854775808,?,'last')",-1,&insert,NULL)==SQLITE_OK);
    const unsigned char embedded[]={65,0,66},invalid_utf8[]={255,254};
    CHECK(sqlite3_bind_text(insert,1,(const char *)embedded,3,SQLITE_STATIC)==SQLITE_OK);
    CHECK(sqlite3_bind_blob(insert,2,"",0,SQLITE_STATIC)==SQLITE_OK);
    CHECK(sqlite3_bind_text(insert,3,(const char *)invalid_utf8,2,SQLITE_STATIC)==SQLITE_OK);
    CHECK(sqlite3_step(insert)==SQLITE_DONE && sqlite3_finalize(insert)==SQLITE_OK);
    CHECK(sqlite3_close(db)==SQLITE_OK);open_owner();begin(1,HSO7_OK);
    hso7_bind binds[]={text("L"),integer(4097)};hso7_expected e=expected();hso7_effect *effect=NULL;
    int rc=hso7_prepare(session,&e,1,binds,2,&effect);CHECK(remember(effect,rc,HSO7_OK).sqlite_rc==SQLITE_OK);
    e=expected();effect=NULL;hso7_row *row=NULL;rc=hso7_step(session,&e,&effect,&row);
    CHECK(remember(effect,rc,HSO7_OK).sqlite_rc==SQLITE_ROW && hso7_row_columns(row)==10);
    e=expected();effect=NULL;rc=hso7_finalize(session,&e,&effect);remember(effect,rc,HSO7_OK);
    finish(0,0);acknowledge();close_owner();CHECK(hso7_destroy(session)==HSO7_OK);session=NULL;
    hso7_cell cell;
    CHECK(hso7_row_cell(row,2,&cell)==HSO7_OK && cell.storage_class==SQLITE_INTEGER && cell.integer==INT64_MAX);
    CHECK(hso7_row_cell(row,3,&cell)==HSO7_OK && cell.storage_class==SQLITE_TEXT && cell.byte_count==3);
    CHECK(memcmp(cell.bytes,embedded,3)==0);
    CHECK(hso7_row_cell(row,4,&cell)==HSO7_OK && cell.storage_class==SQLITE_BLOB && cell.byte_count==0);
    CHECK(hso7_row_cell(row,5,&cell)==HSO7_OK && cell.storage_class==SQLITE_NULL);
    CHECK(hso7_row_cell(row,6,&cell)==HSO7_OK && cell.storage_class==SQLITE_FLOAT && cell.real_bits==UINT64_C(0x3ff8000000000000));
    CHECK(hso7_row_cell(row,7,&cell)==HSO7_OK && cell.storage_class==SQLITE_INTEGER && cell.integer==INT64_MIN);
    CHECK(hso7_row_cell(row,8,&cell)==HSO7_OK && cell.storage_class==SQLITE_TEXT && cell.byte_count==2);
    CHECK(memcmp(cell.bytes,invalid_utf8,2)==0);hso7_row_release(row);
}
int main(int argc,char **argv) {
    CHECK(argc==4);schema=argv[2];database=argv[3];
    CHECK(access(database,F_OK)!=0 && errno==ENOENT);const char *name=argv[1];
    if (!strcmp(name,"success_delivery")) success_and_delivery();
    else if (!strcmp(name,"body_rollback")) body_rollback();
    else if (!strcmp(name,"cancel_body")) cancel_body();
    else if (!strcmp(name,"cancel_before_commit")) cancel_commit(0);
    else if (!strcmp(name,"cancel_after_commit")) cancel_commit(1);
    else if (!strcmp(name,"cancel_after_result")) cancel_after_result();
    else if (!strcmp(name,"close_during_body")) close_during_body();
    else if (!strcmp(name,"busy_then_retry")) busy_then_retry();
    else if (!strcmp(name,"readonly_begin")) readonly_begin_stays_fenced();
    else if (!strcmp(name,"rollback_failure")) real_rollback_failure();
    else if (!strcmp(name,"stale_request")) stale_request();
    else if (!strcmp(name,"close_failure_preserves_commit")) close_failure_preserves_commit();
    else if (!strcmp(name,"three_error_chain")) three_error_chain();
    else if (!strcmp(name,"detached_storage_classes")) detached_storage_classes();
    else CHECK(0);
    for (size_t i=0;i<held_count;++i) { hso7_effect_release(held[i]); }
    hso7_cancel_release(cancel);
    printf("{\"case\":\"%s\",\"calls\":%u,\"passed\":true,\"unknown_session_retained_until_process_exit\":%s}\n",name,calls,session?"true":"false");
    return 0;
}
