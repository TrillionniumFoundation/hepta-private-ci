/* HOST ONLY: synthetic backend contract tests, never NPU evidence. */
#define _GNU_SOURCE
#include "fixture.h"
#include "htpa_bridge.h"
#include "htpa_scope.h"
#include "lsq_model.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <inttypes.h>
#include <float.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static unsigned checks,receipts;
#define CHECK(x) do{checks++;if(!(x)){fprintf(stderr,"HOST_CONTRACT_FAIL line=%d check=%s\n",__LINE__,#x);exit(2);}}while(0)
static float parameters[HTPA_WEIGHTS];
static uint16_t task[]={0x0048,0x4efb,0xd83d,0xde80},worker[]={0x0077,0x0030};
static const char binding[]="1111111111111111111111111111111111111111111111111111111111111111";
static int64_t elapsed_after(long ms){return (int64_t)(htpa_boottime_ns()/UINT64_C(1000000))+ms;}
static int64_t mono_after(long ms){return (int64_t)htpa_monotonic_ns()+(int64_t)ms*INT64_C(1000000);}
static void pause_ms(long ms){struct timespec t={0,ms*1000000L};while(nanosleep(&t,&t)){}}
static void record(const char *name,const HtpaResult *r,int expected){
 CHECK(r->code==expected);CHECK(r->json[0]=='{');if(expected)CHECK(r->output_elements==0);receipts++;
 printf("{\"fixture\":\"HOST_SYNTHETIC_CONTRACT_NOT_HARDWARE\",\"case\":\"%s\",\"receipt\":%s}\n",name,r->json);
}
static HtpaAllocate allocation(long budget){
 HtpaAllocate a={"/host-fixture/native","/host-fixture/dsp",parameters,HTPA_WEIGHTS,
 HTPA_MODEL_SHA,HTPA_HEAD_SHA,binding,task,worker,sizeof(task)/sizeof(*task),sizeof(worker)/sizeof(*worker),
 (int)getuid(),elapsed_after(budget)};return a;
}
static int64_t create(enum FixtureMode mode){
 fixture_mode(mode);HtpaAllocate a=allocation(30000);int code=-1;int64_t id=htpa_allocate(&a,&code);
 CHECK(id>0&&code==0);return id;
}
static void open_ok(int64_t id){HtpaResult r;htpa_open(id,mono_after(10000),elapsed_after(10000),htpa_start(),&r);record("open",&r,0);}
static void close_ok(int64_t id){HtpaResult r;htpa_close(id,htpa_start(),&r);record("close",&r,0);CHECK(strstr(r.json,"\"cleanup_known\":true"));}
static void begin_ok(int64_t id,int64_t m,int64_t e){HtpaResult r;htpa_begin_event(id,m,e,htpa_start(),&r);record("begin",&r,0);}
static void dense_event(int64_t id,int64_t m){
 double x[71]={0};HtpaResult r;for(unsigned s=0;s<11;s++){
 unsigned n=s==0?32u:s<9?64u:71u;htpa_dense(id,(int)(s*2),x,n,m,htpa_start(),&r);record("ordered_dense",&r,0);
 CHECK(r.output_elements==(s<9?64u:28u));}
}
static void load_parameters(void){
 size_t p=0;for(unsigned s=0;s<11;s++){const float *w,*b;unsigned rows,cols;
 CHECK(lsq_parameter(s,&w,&b,&rows,&cols)==0);memcpy(parameters+p,w,(size_t)rows*cols*sizeof(float));p+=(size_t)rows*cols;
 if(s<9){memcpy(parameters+p,b,(size_t)rows*sizeof(float));p+=rows;}}
 CHECK(p==HTPA_WEIGHTS);CHECK(htpa_backend_validate_weights(parameters,p)==0);
}
static void weight_negatives(void){
 CHECK(htpa_backend_validate_weights(parameters,HTPA_WEIGHTS-1)==LSQ_ARGUMENT);size_t p=0;
 for(unsigned s=0;s<11;s++){const float *w,*b;unsigned rows,cols;CHECK(lsq_parameter(s,&w,&b,&rows,&cols)==0);
 size_t n=(size_t)rows*cols+(s<9?rows:0u),pos[]={p,p+(size_t)rows*cols-1,p+n-1};
 for(unsigned j=0;j<3;j++){float saved=parameters[pos[j]];uint32_t bits;memcpy(&bits,&saved,4);bits^=1u;memcpy(parameters+pos[j],&bits,4);
 CHECK(htpa_backend_validate_weights(parameters,HTPA_WEIGHTS)==LSQ_IDENTITY);parameters[pos[j]]=saved;}p+=n;}
 CHECK(p==HTPA_WEIGHTS);float saved=parameters[37380];parameters[37380]=-0.0f;
 CHECK(htpa_backend_validate_weights(parameters,HTPA_WEIGHTS)==LSQ_IDENTITY);parameters[37380]=saved;
 parameters[0]=NAN;CHECK(htpa_backend_validate_weights(parameters,HTPA_WEIGHTS)==LSQ_IDENTITY);load_parameters();
 HtpaAllocate a=allocation(30000);int code=-1;unsigned before=fixture_live();
 a.expected_uid++;CHECK(htpa_allocate(&a,&code)==0);CHECK(fixture_live()==before);
 a=allocation(30000);a.stem_sha=binding;CHECK(htpa_allocate(&a,&code)==0);CHECK(fixture_live()==before);
 a=allocation(30000);a.task_deadline_elapsed_ms=INT64_MAX;CHECK(htpa_allocate(&a,&code)==0);CHECK(fixture_live()==before);
 a=allocation(-1);CHECK(htpa_allocate(&a,&code)==0);CHECK(fixture_live()==before);
}
typedef struct{int64_t id;HtpaResult r;} ThreadCall;
static void *retire_thread(void *v){ThreadCall *a=v;htpa_retire(a->id,htpa_start(),&a->r);return NULL;}
static void *wrong_close_thread(void *v){ThreadCall *a=v;htpa_close(a->id,htpa_start(),&a->r);return NULL;}
static void *cancel_dense_thread(void *v){ThreadCall *a=v;fixture_wait_dense();htpa_retire(a->id,htpa_start(),&a->r);fixture_release();return NULL;}
typedef struct{uint64_t deadline;int seen;} ScopeRead;
static void *other_scope(void *v){ScopeRead *a=v;a->seen=htpa_scope_current(a->deadline);return NULL;}
static void scope_negatives(void){
 atomic_int retired;atomic_init(&retired,0);
 uint64_t taskb=htpa_boottime_ns()+UINT64_C(5000000000),b=htpa_boottime_ns()+UINT64_C(2000000000),m=htpa_monotonic_ns()+UINT64_C(2000000000);
 CHECK(!htpa_scope_enter(taskb,taskb+1,m,&retired));CHECK(!htpa_scope_enter(taskb,b,1,&retired));CHECK(!htpa_scope_enter(taskb,1,m,&retired));
 CHECK(htpa_scope_enter(taskb,b,m,&retired));CHECK(htpa_scope_current(b));CHECK(!htpa_scope_current(b+1));
 CHECK(!htpa_scope_enter(taskb,b,m,&retired));CHECK(htpa_scope_current(b));
 ScopeRead read={b,-1};pthread_t t;CHECK(pthread_create(&t,NULL,other_scope,&read)==0);CHECK(pthread_join(t,NULL)==0);CHECK(read.seen==0);
 atomic_store(&retired,1);CHECK(!htpa_scope_current(b));htpa_scope_leave();CHECK(!htpa_scope_current(b));CHECK(!htpa_scope_enter(taskb,b,m,&retired));
}
static void sequence_tests(void){
 int64_t id=create(FIX_NORMAL);open_ok(id);int64_t m=mono_after(5000),e=elapsed_after(5000);
 begin_ok(id,m,e);dense_event(id,m);begin_ok(id,m,e);dense_event(id,m);
 close_ok(id);unsigned count=fixture_close_calls();close_ok(id);CHECK(fixture_close_calls()==count);
 HtpaResult r;htpa_dense(id,0,NULL,0,m,htpa_start(),&r);record("closed_reject_dense",&r,LSQ_ARGUMENT);
 htpa_close(INT64_MAX,htpa_start(),&r);record("unknown_not_cleanup",&r,LSQ_IDENTITY);CHECK(strstr(r.json,"\"cleanup_known\":false"));
 id=create(FIX_EARLY_DENSE);open_ok(id);m=mono_after(5000);e=elapsed_after(5000);begin_ok(id,m,e);
 double x[71]={0};htpa_dense(id,0,x,32,m,htpa_start(),&r);record("fresh_before_early_failure",&r,0);
 htpa_dense(id,2,x,64,m,htpa_start(),&r);record("early_failure_no_stale_raw",&r,LSQ_RETIRED_OR_DEADLINE);
 CHECK(strstr(r.json,"\"raw_receipt_fresh\":false,\"raw_receipt\":null"));close_ok(id);
 for(unsigned k=0;k<5;k++){id=create(FIX_NORMAL);open_ok(id);m=mono_after(5000);e=elapsed_after(5000);begin_ok(id,m,e);
 unsigned calls=fixture_dense_calls();memset(x,0,sizeof(x));
 if(k==0){htpa_dense(id,22,x,71,m,htpa_start(),&r);record("affine_slot_not_callable",&r,LSQ_ARGUMENT);}
 if(k==1){htpa_dense(id,2,x,64,m,htpa_start(),&r);record("slot_order_rejected",&r,LSQ_STATE_REJECTED);}
 if(k==2){htpa_dense(id,0,x,32,m+1,htpa_start(),&r);record("changed_mono_rejected",&r,LSQ_STATE_REJECTED);}
 if(k==3){x[0]=NAN;htpa_dense(id,0,x,32,m,htpa_start(),&r);record("nan_input_rejected",&r,LSQ_ARGUMENT);}
 if(k==4){x[0]=DBL_MAX;htpa_dense(id,0,x,32,m,htpa_start(),&r);record("float_overflow_rejected",&r,LSQ_ARGUMENT);}
 CHECK(fixture_dense_calls()==calls);close_ok(id);}
}
static void cleanup_and_threads(void){
 HtpaResult r;int64_t id=create(FIX_OPEN_FAIL);
 htpa_open(id,mono_after(5000),elapsed_after(5000),htpa_start(),&r);record("partial_open_retained",&r,LSQ_QNN_FAILURE);
 CHECK(fixture_live()==1);close_ok(id);CHECK(fixture_live()==0);
 id=create(FIX_CLOSE_ONCE);open_ok(id);htpa_close(id,htpa_start(),&r);record("cleanup_pending_retains_id",&r,LSQ_CLEANUP_PENDING);
 CHECK(fixture_live()==1);close_ok(id);CHECK(fixture_live()==0);close_ok(id);
 id=create(FIX_NORMAL);open_ok(id);ThreadCall call;memset(&call,0,sizeof(call));call.id=id;pthread_t t;
 CHECK(pthread_create(&t,NULL,wrong_close_thread,&call)==0);CHECK(pthread_join(t,NULL)==0);
 record("wrong_owner_cannot_free",&call.r,LSQ_WRONG_THREAD);CHECK(fixture_live()==1);close_ok(id);
 for(unsigned i=0;i<32;i++){id=create(FIX_RETIRE_BLOCK);open_ok(id);unsigned before=fixture_close_calls();
 memset(&call,0,sizeof(call));call.id=id;CHECK(pthread_create(&t,NULL,retire_thread,&call)==0);fixture_wait_retire();
 htpa_close(id,htpa_start(),&r);record("retire_borrow_blocks_destroy",&r,LSQ_CLEANUP_PENDING);
 CHECK(fixture_live()==1);CHECK(fixture_close_calls()==before);fixture_release();CHECK(pthread_join(t,NULL)==0);
 record("concurrent_retire",&call.r,0);close_ok(id);CHECK(fixture_live()==0);}
}
static void return_and_capacity(void){
 int64_t id=create(FIX_DENSE_BLOCK);open_ok(id);int64_t m=mono_after(5000),e=elapsed_after(5000);begin_ok(id,m,e);
 ThreadCall call;memset(&call,0,sizeof(call));call.id=id;pthread_t t;CHECK(pthread_create(&t,NULL,cancel_dense_thread,&call)==0);
 double x[32]={0};HtpaResult r;htpa_dense(id,0,x,32,m,htpa_start(),&r);CHECK(pthread_join(t,NULL)==0);
 record("cancelled_dense_not_published",&r,LSQ_RETIRED_OR_DEADLINE);record("dense_concurrent_retire",&call.r,0);CHECK(r.output_elements==0);close_ok(id);
 id=create(FIX_DENSE_DELAY);open_ok(id);m=mono_after(40);e=elapsed_after(40);begin_ok(id,m,e);
 htpa_dense(id,0,x,32,m,htpa_start(),&r);record("late_dense_not_published",&r,LSQ_RETIRED_OR_DEADLINE);
 CHECK(strstr(r.json,"\"raw_receipt_fresh\":true"));close_ok(id);
 id=create(FIX_OPEN_DELAY);htpa_open(id,mono_after(40),elapsed_after(40),htpa_start(),&r);
 record("late_open_retained",&r,LSQ_RETIRED_OR_DEADLINE);CHECK(fixture_live()==1);close_ok(id);
 id=create(FIX_NORMAL);htpa_open(id,mono_after(40),elapsed_after(40),htpa_start(),&r);record("short_original_open",&r,0);
 pause_ms(60);m=mono_after(5000);e=elapsed_after(5000);begin_ok(id,m,e);dense_event(id,m);close_ok(id);
 id=create(FIX_NORMAL);open_ok(id);m=mono_after(5000);e=elapsed_after(5000);begin_ok(id,m,e);
 htpa_begin_event(id,m,e,htpa_start(),&r);record("unfinished_event_not_renewed",&r,LSQ_STATE_REJECTED);close_ok(id);
 int64_t ids[8];for(unsigned i=0;i<8;i++)ids[i]=create(FIX_NORMAL);
 HtpaAllocate a=allocation(30000);int code;CHECK(htpa_allocate(&a,&code)==0);CHECK(fixture_live()==8);
 for(unsigned i=0;i<8;i++)close_ok(ids[i]);CHECK(fixture_live()==0);
 for(unsigned i=0;i<24;i++){id=create(FIX_NORMAL);close_ok(id);}
 htpa_close(ids[0],htpa_start(),&r);record("evicted_id_not_falsely_clean",&r,LSQ_IDENTITY);CHECK(strstr(r.json,"\"cleanup_known\":false"));
 CHECK(fixture_live()==0);
}
int main(void){
 if(getuid()<10000||getuid()!=geteuid()){fprintf(stderr,"HOST test requires actual unprivileged UID >=10000 via reviewed launcher\n");return 77;}
 load_parameters();weight_negatives();scope_negatives();sequence_tests();cleanup_and_threads();return_and_capacity();
 printf("{\"fixture\":\"HOST_SYNTHETIC_CONTRACT_NOT_HARDWARE\",\"summary\":true,\"passed\":true,\"checks\":%u,\"receipts\":%u,\"live_backends\":%u,\"host_uid\":%u}\n",checks,receipts,fixture_live(),(unsigned)getuid());
 return 0;
}
