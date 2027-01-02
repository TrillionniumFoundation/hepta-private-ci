/* Explicit HOST fake backend/clock/UID. Exercises the real grouped registry bridge. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <unistd.h>
#include <sys/syscall.h>
#include "lsq_model.h"
#include "htpg_bridge.h"
#include "htp_process_lease.h"
static atomic_uint assertions;
#define CHECK(x) do{if(!(x)){fprintf(stderr,"check failed %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);}atomic_fetch_add(&assertions,1);}while(0)
static uint64_t clock_value=UINT64_C(10000000000);
uint64_t htpa_boottime_ns(void){return ++clock_value;}
uint64_t htpa_monotonic_ns(void){return ++clock_value;}
static uid_t fixture_uid(void){return 10042;}
#define getuid fixture_uid
#include "../native/htpg_bridge.c"
#undef getuid
enum {FAULT_NONE,FAULT_CACHE_RAW,FAULT_CACHE_SEQUENCE,FAULT_GROUP,FAULT_ROWS,FAULT_NAN,FAULT_EXPIRE,FAULT_FINISH_RAW};
static int fault,close_pending;
static unsigned begins,finishes,executes,closes,destroys;
static const uint64_t event_boot=UINT64_C(40000000000),event_mono=UINT64_C(40000000000);
struct HtpgBackend{atomic_int retired;uint64_t event,sequence,groups[6];unsigned logical,physical;int active,closed;};
static HtpgBackend *live_backend;
static unsigned group_for(unsigned slot){const unsigned first[6]={0,1,4,5,8,9};unsigned g=0;while(g+1<6&&first[g+1]<=slot)g++;return g;}
static void fill_physical(HtpgBackend*b,HtpgBackendResult*r,unsigned group,unsigned rows){
 HtpgPhysical*p=&r->physical;memset(p,0,sizeof(*p));r->physical_fresh=1;r->physical_sequence=++b->sequence;
 p->group=group;p->requested_profile=3232;p->tensor_bits=p->math_bits=32;p->graph_nodes=1;p->graph_tensors=4;
 p->output_elements=p->finite_output_elements=rows;p->math_contract_documented=p->output_payload_finite=1;
 p->started_ns=htpa_boottime_ns();p->returned_ns=htpa_boottime_ns();p->admission_ns=htpa_boottime_ns();p->finished_ns=htpa_boottime_ns();
 p->profile_events=p->positive_3004_count=1;p->positive_3004_us[0]=1;p->profile_complete=p->output_accepted=p->hardware_execute_observed=1;
}
static void result_base(HtpgBackend*b,HtpgBackendResult*r){memset(r,0,sizeof(*r));r->event_id=b->event;r->event_logical_slices=b->logical;r->event_physical_executions=b->physical;r->artifact_pins_verified=r->runtime_current=1;}
int htpg_backend_validate_weights(const float*x,size_t n){return x&&n==HTPG_WEIGHTS?LSQ_OK:LSQ_ARGUMENT;}
int htpg_backend_allocate(const char*binding,uint64_t deadline,HtpgBackend**out){CHECK(binding&&deadline);*out=calloc(1,sizeof(**out));CHECK(*out);atomic_init(&(*out)->retired,0);live_backend=*out;return LSQ_OK;}
int htpg_backend_open(HtpgBackend*b,const char*n,const char*d,uint64_t boot,uint64_t mono,HtpgBackendResult*r){CHECK(n&&d&&boot&&mono);result_base(b,r);fill_physical(b,r,6,32);return LSQ_OK;}
int htpg_backend_begin_event(HtpgBackend*b,uint64_t id,uint64_t boot,uint64_t mono,HtpgBackendResult*r){begins++;CHECK(id>0&&boot==event_boot&&mono==event_mono&&!b->active);b->event=id;b->logical=b->physical=0;b->active=1;memset(b->groups,0,sizeof(b->groups));result_base(b,r);return LSQ_OK;}
static int retire_during_dense;
static pthread_mutex_t retire_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t retire_condition=PTHREAD_COND_INITIALIZER;
static int dense_entered,retirement_done;
int htpg_backend_dense(HtpgBackend*b,uint64_t id,unsigned slot,const double*x,unsigned cols,double*y,unsigned rows,uint64_t boot,uint64_t mono,HtpgBackendResult*r){
 CHECK(id==b->event&&slot==b->logical&&b->active&&boot==event_boot&&mono==event_mono&&x&&cols);executes++;
 result_base(b,r);unsigned g=group_for(slot);const unsigned first[6]={0,1,4,5,8,9},sizes[6]={64,192,64,192,64,56};int fresh=slot==first[g];
 if(fresh){fill_physical(b,r,g,sizes[g]);b->groups[g]=r->physical_sequence;b->physical++;}
 r->slice_present=1;r->slice.event_id=id;r->slice.logical_slot=slot;r->slice.group=g;r->slice.rows=rows;r->slice.row_offset=(slot-first[g])*rows;r->slice.physical_sequence=b->groups[g];r->slice.physical_fresh=fresh;r->slice.output_admitted=1;r->slice.admission_ns=htpa_boottime_ns();
 for(unsigned j=0;j<rows;j++)y[j]=(double)(float)(slot*.01+j*.001);
 b->logical++;r->event_logical_slices=b->logical;r->event_physical_executions=b->physical;
 if(fault==FAULT_CACHE_RAW&&!fresh)fill_physical(b,r,g,sizes[g]);
 if(fault==FAULT_CACHE_SEQUENCE&&!fresh)r->slice.physical_sequence++;
 if(fault==FAULT_GROUP)r->slice.group++;
 if(fault==FAULT_ROWS&&fresh)r->physical.output_elements--;
 if(fault==FAULT_NAN)y[rows-1]=NAN;
 if(fault==FAULT_EXPIRE)clock_value=boot;
 if(retire_during_dense){pthread_mutex_lock(&retire_lock);dense_entered=1;pthread_cond_broadcast(&retire_condition);while(!retirement_done)pthread_cond_wait(&retire_condition,&retire_lock);pthread_mutex_unlock(&retire_lock);}
 return LSQ_OK;
}
int htpg_backend_finish_event(HtpgBackend*b,uint64_t id,uint64_t boot,uint64_t mono,HtpgBackendResult*r){finishes++;CHECK(b->active&&id==b->event&&boot==event_boot&&mono==event_mono&&b->logical==11&&b->physical==6);result_base(b,r);b->active=0;r->event_finished=1;if(fault==FAULT_FINISH_RAW)r->physical_fresh=1;return LSQ_OK;}
void htpg_backend_retire(HtpgBackend*b){if(b)atomic_store(&b->retired,1);}
int htpg_backend_close(HtpgBackend*b,HtpgBackendResult*r){closes++;result_base(b,r);if(close_pending){r->code=LSQ_CLEANUP_PENDING;return LSQ_CLEANUP_PENDING;}b->closed=1;r->bank_closed=r->control_destroyed=r->runtime_closed=r->cleanup_known=1;return LSQ_OK;}
int htpg_backend_destroy(HtpgBackend*b){CHECK(b&&b->closed);destroys++;free(b);live_backend=NULL;return LSQ_OK;}
static FILE *trace;
static void save(const char*name,const HtpgResult*r){fprintf(trace,"{\"test\":\"%s\",\"receipt\":%s}\n",name,r->json);CHECK(!ferror(trace));}
static int64_t make(void){
 clock_value=UINT64_C(10000000000);fault=close_pending=retire_during_dense=0;
 static float weights[HTPG_WEIGHTS];uint16_t task[]={0x4efb,0x52a1},worker[]={0x77};
 HtpgAllocate a={"/private/native","/private/dsp",weights,HTPG_WEIGHTS,HTPG_MODEL_SHA,HTPG_HEAD_SHA,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",task,worker,2,1,10042,100000};
 int code;int64_t id=htpg_allocate(&a,&code);CHECK(id>0&&code==LSQ_OK);HtpgResult r;htpg_open(id,event_mono,event_boot/1000000,htpg_start(),&r);CHECK(r.code==LSQ_OK);save("open",&r);return id;
}
static HtpgResult begin(int64_t id,int64_t admitted){HtpgResult r;htpg_begin_event(id,admitted,event_mono,event_boot/1000000,htpg_start(),&r);save("begin",&r);return r;}
static HtpgResult call(int64_t id,int64_t admitted,unsigned slot){double x[71]={0};HtpgResult r;htpg_dense(id,admitted,(int)slot*2,x,slot==0?32:slot>=9?71:64,event_mono,htpg_start(),&r);save("dense",&r);return r;}
static HtpgResult end(int64_t id,int64_t admitted){HtpgResult r;htpg_finish_event(id,admitted,event_mono,event_boot/1000000,htpg_start(),&r);save("finish",&r);return r;}
static void close_owner(int64_t id){close_pending=0;HtpgResult r;htpg_close(id,htpg_start(),&r);CHECK(r.code==LSQ_OK);save("close",&r);}
static Session*session(int64_t id){for(unsigned i=0;i<SESSION_SLOTS;i++)if(sessions[i]&&sessions[i]->id==id)return sessions[i];return NULL;}
static void eleven(int64_t id,int64_t admitted){for(unsigned slot=0;slot<11;slot++){HtpgResult r=call(id,admitted,slot);CHECK(r.code==LSQ_OK&&r.output_elements==(slot<9?64u:28u));}}
typedef struct{int64_t id,event;int wrong_thread;} ThreadCall;
static void*foreign(void*opaque){ThreadCall*t=opaque;HtpgResult r;
 if(t->wrong_thread){r=call(t->id,t->event,0);CHECK(r.code==LSQ_WRONG_THREAD);return NULL;}
 pthread_mutex_lock(&retire_lock);while(!dense_entered)pthread_cond_wait(&retire_condition,&retire_lock);pthread_mutex_unlock(&retire_lock);
 htpg_retire(t->id,htpg_start(),&r);CHECK(r.code==LSQ_OK);
 pthread_mutex_lock(&retire_lock);retirement_done=1;pthread_cond_broadcast(&retire_condition);pthread_mutex_unlock(&retire_lock);return NULL;
}
int main(int argc,char**argv){CHECK(argc==2);trace=fopen(argv[1],"wx");CHECK(trace);unsigned cases=0;HtpgResult r;int64_t id;
 id=make();r=begin(id,9001);CHECK(r.code==LSQ_OK);eleven(id,9001);CHECK(session(id)->active_event&&session(id)->dense_events==0&&session(id)->hardware_receipts==6);r=end(id,9001);CHECK(r.code==LSQ_OK&&!session(id)->active_event&&session(id)->dense_events==1);r=begin(id,9020);CHECK(r.code==LSQ_OK&&live_backend->event==9020);eleven(id,9020);r=end(id,9020);CHECK(r.code==LSQ_OK&&session(id)->dense_accepted==22&&session(id)->hardware_receipts==12);close_owner(id);cases++;
 id=make();unsigned before=begins;r=begin(id,0);CHECK(r.code!=LSQ_OK&&begins==before);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);for(unsigned i=0;i<3;i++)CHECK(call(id,9001,i).code==LSQ_OK);before=finishes;r=end(id,9001);CHECK(r.code!=LSQ_OK&&finishes==before);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);r=begin(id,9002);CHECK(r.code!=LSQ_OK);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);before=executes;r=call(id,9002,0);CHECK(r.code!=LSQ_OK&&executes==before);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);double x[32]={0};before=executes;htpg_dense(id,9001,0,x,32,event_mono+1,htpg_start(),&r);CHECK(r.code!=LSQ_OK&&executes==before);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);r=call(id,9001,1);CHECK(r.code!=LSQ_OK);close_owner(id);cases++;
 for(int f=FAULT_CACHE_RAW;f<=FAULT_EXPIRE;f++){
  id=make();CHECK(begin(id,9001).code==LSQ_OK);
  if(f==FAULT_CACHE_RAW||f==FAULT_CACHE_SEQUENCE){CHECK(call(id,9001,0).code==LSQ_OK);CHECK(call(id,9001,1).code==LSQ_OK);fault=f;r=call(id,9001,2);}else{fault=f;r=call(id,9001,0);}
  CHECK(r.code!=LSQ_OK&&r.output_elements==0&&atomic_load(&session(id)->retired));close_owner(id);cases++;
 }
 id=make();CHECK(begin(id,9001).code==LSQ_OK);eleven(id,9001);before=finishes;r=end(id,9002);CHECK(r.code!=LSQ_OK&&finishes==before);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);eleven(id,9001);fault=FAULT_FINISH_RAW;r=end(id,9001);CHECK(r.code!=LSQ_OK&&session(id)->dense_events==0);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);eleven(id,9001);CHECK(end(id,9001).code==LSQ_OK);r=begin(id,9001);CHECK(r.code!=LSQ_OK);close_owner(id);cases++;
 id=make();close_pending=1;before=destroys;htpg_close(id,htpg_start(),&r);CHECK(r.code==LSQ_CLEANUP_PENDING&&destroys==before&&session(id)->backend!=NULL);save("cleanup_pending",&r);close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);pthread_t t;ThreadCall arg={id,9001,1};before=executes;CHECK(!pthread_create(&t,NULL,foreign,&arg));CHECK(!pthread_join(t,NULL));CHECK(executes==before&&!atomic_load(&session(id)->retired));close_owner(id);cases++;
 id=make();CHECK(begin(id,9001).code==LSQ_OK);arg=(ThreadCall){id,9001,0};dense_entered=retirement_done=0;retire_during_dense=1;CHECK(!pthread_create(&t,NULL,foreign,&arg));r=call(id,9001,0);CHECK(!pthread_join(t,NULL));CHECK(r.code!=LSQ_OK&&r.output_elements==0&&atomic_load(&session(id)->retired));close_owner(id);cases++;
 int old_owner,new_owner;CHECK(htp_process_lease_take(&old_owner));CHECK(!htp_process_lease_take(&new_owner));CHECK(!htp_process_lease_release(&new_owner));CHECK(!htp_process_lease_take(&new_owner));CHECK(htp_process_lease_release(&old_owner));CHECK(htp_process_lease_take(&new_owner));CHECK(!htp_process_lease_take(&old_owner));CHECK(htp_process_lease_release(&new_owner));cases++;
 CHECK(!fclose(trace));printf("{\"schema\":\"hepta.grouped-jni-bridge.host-contract.v1\",\"passed\":true,\"cases\":%u,\"assertions\":%u,\"real_grouped_bridge\":true,\"explicit_fake_backend_uid_clocks\":true,\"actual_android_execution\":false,\"actual_htp_execution\":false}\n",cases,(unsigned)atomic_load(&assertions));return 0;
}
