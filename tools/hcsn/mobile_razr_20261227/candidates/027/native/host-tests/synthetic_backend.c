/* TEST ONLY: synthetic lifecycle stimuli, no QNN or dense math.
 * Never link into the production libhepta_leased316_htp.so. */
#define _GNU_SOURCE
#include "fixture.h"
#include "htpa_backend.h"
#include "htpa_scope.h"
#include "lsq_model.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>
struct HtpaBackend { atomic_int retired; int owner_tid,mode,opened,closed,close_once; unsigned dense; HtpaRaw last; };
static atomic_int selected_mode;
static atomic_uint live_count,dense_count,close_count;
static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed=PTHREAD_COND_INITIALIZER;
static int retire_entered,dense_entered,released;
static void die(const char *s){fprintf(stderr,"HOST_FIXTURE_FAILURE: %s\n",s);abort();}
void fixture_mode(enum FixtureMode mode){
 pthread_mutex_lock(&gate);retire_entered=0;dense_entered=0;released=0;pthread_mutex_unlock(&gate);
 atomic_store(&selected_mode,mode);
}
static void wait_flag(int *value){
 struct timespec until;if(clock_gettime(CLOCK_REALTIME,&until))die("clock");until.tv_sec+=5;
 pthread_mutex_lock(&gate);
 while(!*value)if(pthread_cond_timedwait(&changed,&gate,&until))die("bounded wait timeout");
 pthread_mutex_unlock(&gate);
}
void fixture_wait_retire(void){wait_flag(&retire_entered);}
void fixture_wait_dense(void){wait_flag(&dense_entered);}
void fixture_release(void){pthread_mutex_lock(&gate);released=1;pthread_cond_broadcast(&changed);pthread_mutex_unlock(&gate);}
unsigned fixture_live(void){return atomic_load(&live_count);}
unsigned fixture_dense_calls(void){return atomic_load(&dense_count);}
unsigned fixture_close_calls(void){return atomic_load(&close_count);}
static void pause_ms(long ms){struct timespec t={0,ms*1000000L};while(nanosleep(&t,&t)){}}
static void raw_stimulus(HtpaBackend *b,HtpaBackendResult *r,unsigned slot,unsigned rows){
 memset(r,0,sizeof(*r));r->artifact_pins_verified=1;r->runtime_current=1;r->raw_fresh=1;
 HtpaRaw *q=&r->raw;q->slot=slot;q->requested_profile=3232;q->tensor_bits=32;q->math_bits=32;
 q->graph_nodes=1;q->graph_tensors=4;q->output_elements=rows;q->finite_output_elements=rows;
 q->math_contract_documented=1;q->output_payload_finite=1;
 q->started_ns=htpa_boottime_ns();q->returned_ns=htpa_boottime_ns();q->admission_ns=htpa_boottime_ns();q->finished_ns=htpa_boottime_ns();
 q->profile_events=6;q->positive_3004_count=1;q->positive_3004_us[0]=1;
 q->profile_complete=1;q->output_accepted=1;q->hardware_execute_observed=1;
 b->last=*q;snprintf(r->stage,sizeof(r->stage),"HOST_SYNTHETIC_STIMULUS_NOT_HARDWARE");
}
int htpa_backend_allocate(const char *binding,uint64_t deadline,HtpaBackend **out){
 if(!binding||!deadline||!out)return LSQ_ARGUMENT;
 *out=calloc(1,sizeof(**out));if(!*out)return LSQ_ARGUMENT;
 (*out)->owner_tid=(int)syscall(SYS_gettid);(*out)->mode=atomic_load(&selected_mode);atomic_init(&(*out)->retired,0);
 atomic_fetch_add(&live_count,1);return LSQ_OK;
}
int htpa_backend_open(HtpaBackend *b,const char *native_dir,const char *dsp_dir,uint64_t boot,uint64_t mono,HtpaBackendResult *r){
 (void)native_dir;(void)dsp_dir;(void)boot;(void)mono;b->opened=1;
 if(b->mode==FIX_OPEN_FAIL){memset(r,0,sizeof(*r));r->code=LSQ_QNN_FAILURE;snprintf(r->stage,sizeof(r->stage),"HOST_FIXTURE_PARTIAL_OPEN");return r->code;}
 if(b->mode==FIX_OPEN_DELAY)pause_ms(80);
 raw_stimulus(b,r,11,32);return LSQ_OK;
}
int htpa_backend_dense(HtpaBackend *b,unsigned slot,const double *input,unsigned count,double *out,unsigned rows,uint64_t boot,uint64_t mono,HtpaBackendResult *r){
 (void)input;(void)count;(void)boot;(void)mono;b->dense++;atomic_fetch_add(&dense_count,1);
 if(b->mode==FIX_EARLY_DENSE&&b->dense==2){
  memset(r,0,sizeof(*r));r->raw=b->last;r->raw_fresh=0;r->code=LSQ_RETIRED_OR_DEADLINE;
  snprintf(r->stage,sizeof(r->stage),"HOST_FIXTURE_NO_NEW_RAW");return r->code;
 }
 if(b->mode==FIX_DENSE_BLOCK){
  pthread_mutex_lock(&gate);dense_entered=1;pthread_cond_broadcast(&changed);pthread_mutex_unlock(&gate);wait_flag(&released);
 }
 if(b->mode==FIX_DENSE_DELAY)pause_ms(80);
 /* Accepting synthetic result after cancel/expiry deliberately tests registry rejection. */
 for(unsigned i=0;i<rows;i++)out[i]=(double)(float)(i+slot);
 raw_stimulus(b,r,slot,rows);return LSQ_OK;
}
void htpa_backend_retire(HtpaBackend *b){
 if(!b)return;
 atomic_store(&b->retired,1);
 if(b->mode==FIX_RETIRE_BLOCK&&(int)syscall(SYS_gettid)!=b->owner_tid){
  pthread_mutex_lock(&gate);retire_entered=1;pthread_cond_broadcast(&changed);pthread_mutex_unlock(&gate);wait_flag(&released);
 }
}
int htpa_backend_close(HtpaBackend *b,HtpaBackendResult *r){
 memset(r,0,sizeof(*r));atomic_fetch_add(&close_count,1);
 if(b->mode==FIX_CLOSE_ONCE&&b->opened&&!b->close_once++){r->code=LSQ_CLEANUP_PENDING;return r->code;}
 b->closed=1;r->cleanup_known=1;r->bank_closed=1;r->control_destroyed=1;r->runtime_closed=1;return LSQ_OK;
}
int htpa_backend_destroy(HtpaBackend *b){
 if(!b||!b->closed)return LSQ_CLEANUP_PENDING;
 atomic_fetch_sub(&live_count,1);free(b);return LSQ_OK;
}
