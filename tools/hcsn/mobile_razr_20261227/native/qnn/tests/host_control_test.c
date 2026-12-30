/* Host guard tests use the production C control functions.
 * QNN signal/free callbacks below are explicitly synthetic. No QNN library is loaded.
 */
#include "../source/hcsn_qnn_jni.c"
#include <assert.h>
#include <signal.h>
#include <stdatomic.h>
static _Atomic unsigned checks;
#define CHECK(x) do{atomic_fetch_add(&checks,1);if(!(x)){fprintf(stderr,"FAILED %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);}}while(0)
static pthread_mutex_t mock_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t mock_changed=PTHREAD_COND_INITIALIZER;
static unsigned mock_calls;
static int mock_mode,mock_hardware_done,mock_entered,cancel_done,cancel_drained;
static Snapshot cancellation;
static Qnn_ErrorHandle_t fake_trigger(Qnn_SignalHandle_t signal) {
  CHECK(signal==(Qnn_SignalHandle_t)(uintptr_t)1);
  pthread_mutex_lock(&mock_mutex);mock_calls++;pthread_cond_broadcast(&mock_changed);
  if(mock_mode==1&&mock_calls==1){pthread_mutex_unlock(&mock_mutex);return QNN_SIGNAL_ERROR_SIGNAL_IDLE;}
  if(mock_mode==2){pthread_mutex_unlock(&mock_mutex);return QNN_SIGNAL_ERROR_UNSUPPORTED;}
  mock_entered=1;pthread_cond_broadcast(&mock_changed);
  while(!mock_hardware_done)pthread_cond_wait(&mock_changed,&mock_mutex);
  pthread_mutex_unlock(&mock_mutex);return QNN_SUCCESS;
}
static void reset_mock(int mode) {
  pthread_mutex_lock(&mock_mutex);mock_calls=0;mock_mode=mode;mock_hardware_done=0;mock_entered=0;
  cancel_done=0;cancel_drained=0;memset(&cancellation,0,sizeof(cancellation));pthread_mutex_unlock(&mock_mutex);
}
static void initialize(NativeHandle *h) {
  memset(h,0,sizeof(*h));h->id=9001;h->uid=getuid();h->pid=getpid();h->owner_tid=this_tid();h->owner=pthread_self();
  h->deadline=boot_ms()+2000;h->phase=PH_READY;h->refs=1;
  h->signal=(Qnn_SignalHandle_t)(uintptr_t)1;h->api.signalTrigger=fake_trigger;
  registered_handle=h;
}
static void pause_ms(long millis) {
  struct timespec t={millis/1000,(millis%1000)*1000000};nanosleep(&t,NULL);
}
static void *cancel_worker(void *arg) {
  int a=0,q=0;int r=cancel_and_drain((NativeHandle *)arg,&a,&q,&cancellation);
  pthread_mutex_lock(&mock_mutex);cancel_drained=r;cancel_done=1;pthread_cond_broadcast(&mock_changed);
  pthread_mutex_unlock(&mock_mutex);return NULL;
}
static void wait_for_trigger(int error_mode) {
  pthread_mutex_lock(&mock_mutex);
  while(error_mode?!mock_calls:!mock_entered)pthread_cond_wait(&mock_changed,&mock_mutex);
  pthread_mutex_unlock(&mock_mutex);
}
static void return_hardware(void) {
  pthread_mutex_lock(&mock_mutex);mock_hardware_done=1;pthread_cond_broadcast(&mock_changed);pthread_mutex_unlock(&mock_mutex);
}
static void exercise_abort(int mode,int deadline_cause) {
  NativeHandle h;initialize(&h);reset_mock(mode);Snapshot s;pthread_t cancel_thread;
  CHECK(begin_operation(&h,boot_ms()+(deadline_cause?25:1000),PH_READY,PH_EXECUTING));
  CHECK(enter_qnn_call(&h));
  if(!deadline_cause)CHECK(pthread_create(&cancel_thread,NULL,cancel_worker,&h)==0);
  wait_for_trigger(mode==2);
  pthread_mutex_lock(&mock_mutex);CHECK(!cancel_done);CHECK(mock_calls>0);
  if(mode==1)CHECK(mock_calls>=2);pthread_mutex_unlock(&mock_mutex);
  CHECK(h.qnn_sequence==1);
  return_hardware();leave_qnn_call(&h);
  CHECK(!finish_operation(&h,1,&s));CHECK(s.cancel_requested);CHECK(s.qnn_returned);
  CHECK(!h.active&&!h.watchdog_live&&!h.qnn_active&&!h.triggering);
  if(!deadline_cause){CHECK(pthread_join(cancel_thread,NULL)==0);CHECK(cancel_done&&cancel_drained);}
  if(mode==2){CHECK(s.trigger_error&&!s.trigger_succeeded);}
  else CHECK(s.trigger_succeeded);
  if(deadline_cause)CHECK(s.deadline_expired);
  CHECK(!begin_operation(&h,boot_ms()+100,PH_READY,PH_EXECUTING));registered_handle=NULL;
}
static int wrong_thread_result;
static void *wrong_thread(void *arg) {
  NativeHandle *h=(NativeHandle *)arg;wrong_thread_result=begin_operation(h,boot_ms()+100,PH_READY,PH_EXECUTING);return NULL;
}
static unsigned free_signal_calls,free_context_calls,free_backend_calls;static int free_fail;
static Qnn_ErrorHandle_t fake_free_signal(Qnn_SignalHandle_t s) {
  CHECK(s!=(void *)0);free_signal_calls++;return free_fail==1?QNN_SIGNAL_ERROR_SIGNAL_IN_USE:QNN_SUCCESS;
}
static Qnn_ErrorHandle_t fake_free_context(Qnn_ContextHandle_t c,Qnn_ProfileHandle_t p) {
  CHECK(c!=(void *)0&&p==NULL);free_context_calls++;return free_fail==2?QNN_COMMON_ERROR_GENERAL:QNN_SUCCESS;
}
static Qnn_ErrorHandle_t fake_free_backend(Qnn_BackendHandle_t b) {
  CHECK(b!=(void *)0);free_backend_calls++;return QNN_SUCCESS;
}
static void cleanup_test(void) {
  NativeHandle h;initialize(&h);h.api.signalFree=fake_free_signal;h.api.contextFree=fake_free_context;h.api.backendFree=fake_free_backend;
  h.context=(void *)(uintptr_t)2;h.backend=(void *)(uintptr_t)3;
  Cleanup c;memset(&c,0xff,sizeof(c));free_signal_calls=free_context_calls=free_backend_calls=0;free_fail=1;
  CHECK(!cleanup_resources(&h,&c));CHECK(h.signal&&h.context&&h.backend);
  CHECK(free_signal_calls==1&&!free_context_calls&&!free_backend_calls);
  free_fail=2;memset(&c,0xff,sizeof(c));h.error[0]=0;
  CHECK(!cleanup_resources(&h,&c));CHECK(!h.signal&&h.context&&h.backend);
  CHECK(free_signal_calls==2&&free_context_calls==1&&!free_backend_calls);
  free_fail=0;memset(&c,0xff,sizeof(c));h.error[0]=0;
  CHECK(cleanup_resources(&h,&c));CHECK(!h.context&&!h.backend);
  CHECK(free_signal_calls==2&&free_context_calls==2&&free_backend_calls==1);
  registered_handle=NULL;
}
int main(void) {
  alarm(15);CHECK(ensure_registry());NativeHandle h;Snapshot s;pthread_t t;
  initialize(&h);CHECK(!begin_operation(&h,boot_ms(),PH_READY,PH_EXECUTING));
  h.error[0]=0;CHECK(!begin_operation(&h,h.deadline+1,PH_READY,PH_EXECUTING));
  h.error[0]=0;CHECK(!begin_operation(&h,boot_ms()+100,PH_ALLOCATED,PH_OPENING));
  CHECK(pthread_create(&t,NULL,wrong_thread,&h)==0);CHECK(pthread_join(t,NULL)==0);CHECK(!wrong_thread_result);
  h.error[0]=0;CHECK(begin_operation(&h,boot_ms()+1000,PH_READY,PH_EXECUTING));
  CHECK(!begin_operation(&h,boot_ms()+1000,PH_READY,PH_EXECUTING));h.error[0]=0;
  CHECK(enter_qnn_call(&h));leave_qnn_call(&h);CHECK(finish_operation(&h,1,&s));
  CHECK(s.call_id==1&&s.phase==PH_READY&&!s.active&&!s.cancel_requested);
  int a,q;CHECK(cancel_and_drain(&h,&a,&q,&s));CHECK(!a&&!q&&!s.trigger_attempted);
  CHECK(!begin_operation(&h,boot_ms()+100,PH_READY,PH_EXECUTING));registered_handle=NULL;
  initialize(&h);CHECK(begin_operation(&h,boot_ms()+10,PH_READY,PH_EXECUTING));pause_ms(20);
  CHECK(!enter_qnn_call(&h));CHECK(!finish_operation(&h,1,&s));
  CHECK(s.deadline_expired&&!s.trigger_attempted);registered_handle=NULL;
  exercise_abort(0,0);exercise_abort(1,0);exercise_abort(2,0);exercise_abort(0,1);
  cleanup_test();
  initialize(&h);h.signal=NULL;CHECK(setenv("ADSP_LIBRARY_PATH","original-test",1)==0);
  snprintf(h.dsp_dir,sizeof(h.dsp_dir),"/tmp/hepta-guard-fixture");CHECK(acquire_environment(&h));
  CHECK(setenv("ADSP_LIBRARY_PATH","foreign-test",1)==0);Cleanup c;memset(&c,0xff,sizeof(c));
  CHECK(!cleanup_resources(&h,&c));CHECK(!strcmp(getenv("ADSP_LIBRARY_PATH"),"foreign-test")&&h.environment_held);
  CHECK(setenv("ADSP_LIBRARY_PATH",h.leased_adsp,1)==0);h.error[0]=0;memset(&c,0xff,sizeof(c));
  CHECK(cleanup_resources(&h,&c));CHECK(!strcmp(getenv("ADSP_LIBRARY_PATH"),"original-test"));
  unsetenv("ADSP_LIBRARY_PATH");registered_handle=NULL;
  printf("{\"schema\":\"hepta.qnn-app-host-control-test.v1\",\"passed\":true,\"assertions\":%u,"
    "\"synthetic_signal_callbacks\":true,\"qnn_runtime_loaded\":false,\"app_runtime_qualified\":false}\n",atomic_load(&checks));
  return 0;
}
