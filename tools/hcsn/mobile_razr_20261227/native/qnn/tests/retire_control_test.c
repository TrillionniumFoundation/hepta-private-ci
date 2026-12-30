/* Actual candidate control/JNI code with explicitly synthetic QNN callbacks
 * and minimal JNI string/exception handles. No QNN runtime, Android App or
 * device is used. Condition variables control the admitted-call interleavings. */
#include "../source/hcsn_qnn_jni.c"
#include <signal.h>
#include <stdatomic.h>
static _Atomic unsigned checks;
#define CHECK(x) do{atomic_fetch_add(&checks,1);if(!(x)){fprintf(stderr,"FAILED %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);}}while(0)
static _Thread_local int pending_exception;
static jboolean j_exception(JNIEnv *e){(void)e;return pending_exception?JNI_TRUE:JNI_FALSE;}
static jclass j_class(JNIEnv *e,const char *name){(void)e;(void)name;return (jclass)(uintptr_t)1;}
static jint j_throw(JNIEnv *e,jclass cls,const char *why){(void)e;(void)cls;(void)why;pending_exception=1;return 0;}
static void j_delete(JNIEnv *e,jobject obj){(void)e;(void)obj;}
static jstring j_string(JNIEnv *e,const char *text){(void)e;char *p=strdup(text);CHECK(p!=NULL);return (jstring)p;}
static const struct JNINativeInterface j_api={.ExceptionCheck=j_exception,.FindClass=j_class,
  .ThrowNew=j_throw,.DeleteLocalRef=j_delete,.NewStringUTF=j_string};
static JNIEnv j_env=&j_api;

static Qnn_ErrorHandle_t caps[3];static unsigned cap_calls;
static _Atomic unsigned trigger_calls,signal_create_calls,signal_free_calls,context_free_calls,backend_free_calls;
static int context_free_failure;
static Qnn_ErrorHandle_t cap_query(QnnProperty_Key_t key){
  cap_calls++;
  if(key==QNN_PROPERTY_SIGNAL_SUPPORT_ABORT)return caps[0];
  if(key==QNN_PROPERTY_GRAPH_SUPPORT_FINALIZE_SIGNAL)return caps[1];
  if(key==QNN_PROPERTY_GRAPH_SUPPORT_EXECUTE_SIGNAL)return caps[2];
  CHECK(0);return QNN_PROPERTY_ERROR_UNKNOWN_KEY;
}
static Qnn_ErrorHandle_t signal_create(Qnn_BackendHandle_t backend,const QnnSignal_Config_t **config,Qnn_SignalHandle_t *out){
  (void)backend;(void)config;atomic_fetch_add(&signal_create_calls,1);*out=(void *)(uintptr_t)1;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t signal_trigger(Qnn_SignalHandle_t s){(void)s;atomic_fetch_add(&trigger_calls,1);return QNN_SUCCESS;}
static Qnn_ErrorHandle_t signal_free(Qnn_SignalHandle_t s){CHECK(s!=NULL);atomic_fetch_add(&signal_free_calls,1);return QNN_SUCCESS;}
static Qnn_ErrorHandle_t context_free(Qnn_ContextHandle_t c,Qnn_ProfileHandle_t p){
  CHECK(c==(void *)(uintptr_t)2&&p==NULL);atomic_fetch_add(&context_free_calls,1);
  return context_free_failure?QNN_COMMON_ERROR_GENERAL:QNN_SUCCESS;
}
static Qnn_ErrorHandle_t backend_free(Qnn_BackendHandle_t b){
  CHECK(b==(void *)(uintptr_t)3);atomic_fetch_add(&backend_free_calls,1);return QNN_SUCCESS;
}
static NativeHandle *new_handle(enum CancellationMode mode){
  CHECK(registered_handle==NULL);NativeHandle *h=calloc(1,sizeof(*h));CHECK(h!=NULL);
  h->id=9001;h->uid=getuid();h->pid=getpid();h->owner_tid=this_tid();h->owner=pthread_self();
  h->deadline=boot_ms()+5000;h->phase=PH_READY;h->cancellation_mode=mode;
  h->api.propertyHasCapability=cap_query;h->api.signalCreate=signal_create;h->api.signalTrigger=signal_trigger;h->api.signalFree=signal_free;
  h->api.contextFree=context_free;h->api.backendFree=backend_free;
  caps[0]=caps[1]=caps[2]=QNN_PROPERTY_NOT_SUPPORTED;cap_calls=0;pending_exception=0;
  atomic_store(&trigger_calls,0);atomic_store(&signal_create_calls,0);atomic_store(&signal_free_calls,0);
  atomic_store(&context_free_calls,0);atomic_store(&backend_free_calls,0);context_free_failure=0;
  registered_handle=h;return h;
}
static void forget_handle(NativeHandle *h){
  CHECK(!h->active&&!h->watchdog_live&&!h->qnn_active&&!h->triggering&&!h->refs);
  CHECK(registered_handle==h);registered_handle=NULL;free(h);
}
static void expect_text(const char *text,const char *part){CHECK(text!=NULL&&strstr(text,part)!=NULL);}
static void close_released(NativeHandle *h){
  uint64_t id=h->id;char *text=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&j_env,NULL,(jlong)id);
  CHECK(!pending_exception);expect_text(text,"\"all_released\":true");expect_text(text,"\"signal\":null");
  expect_text(text,"hepta.hcsn-qnn-native-retire-drain.v1");CHECK(registered_handle==NULL);free(text);
}
static void resources(NativeHandle *h){h->context=(void *)(uintptr_t)2;h->backend=(void *)(uintptr_t)3;}
static void check_no_release(void){CHECK(atomic_load(&signal_free_calls)==0&&atomic_load(&context_free_calls)==0&&atomic_load(&backend_free_calls)==0);}
static void active_close_retained(NativeHandle *h){
  char *text=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&j_env,NULL,(jlong)h->id);
  CHECK(!pending_exception);expect_text(text,"ACTIVE_NATIVE_RESOURCE_RETAINED");expect_text(text,"\"all_released\":false");
  CHECK(registered_handle==h&&h->context&&h->backend);check_no_release();free(text);
  Cleanup c;memset(&c,0xff,sizeof(c));CHECK(!cleanup_resources(h,&c));check_no_release();
}
typedef struct {NativeHandle *h;_Atomic int done;char *receipt;int threw;} Cancel;
static void *cancel_thread(void *arg){
  Cancel *c=arg;c->receipt=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeCancel(&j_env,NULL,(jlong)c->h->id);
  c->threw=pending_exception;atomic_store(&c->done,1);return NULL;
}
static void wait_retired(NativeHandle *h){
  pthread_mutex_lock(&registry_mutex);
  while(!h->cancel_requested)pthread_cond_wait(&registry_changed,&registry_mutex);
  CHECK(h->active&&h->watchdog_live);pthread_mutex_unlock(&registry_mutex);
}
static void check_cancel_receipt(Cancel *c,int active_qnn){
  CHECK(atomic_load(&c->done)&&!c->threw);expect_text(c->receipt,"\"cancel_drained\":true");
  expect_text(c->receipt,"\"cancellation_mode\":\"retire-and-drain\"");expect_text(c->receipt,"\"signal_trigger_attempted\":false");
  expect_text(c->receipt,"\"in_flight_abort_evidence\":false");expect_text(c->receipt,"\"permanently_retired\":true");
  expect_text(c->receipt,active_qnn?"\"in_flight_retire_and_drain_evidence\":true":"\"in_flight_retire_and_drain_evidence\":false");
  CHECK(atomic_load(&trigger_calls)==0&&atomic_load(&signal_create_calls)==0);free(c->receipt);
}
static void capability_tests(void){
  for(unsigned pattern=0;pattern<8;pattern++){
    NativeHandle *h=new_handle(CM_RETIRE_DRAIN);
    h->api.signalCreate=NULL;h->api.signalTrigger=NULL;h->api.signalFree=NULL;
    for(unsigned i=0;i<3;i++)caps[i]=(pattern&(1u<<i))?QNN_PROPERTY_SUPPORTED:QNN_PROPERTY_NOT_SUPPORTED;
    CHECK(admit_cancellation_capabilities(h));CHECK(h->cancellation_admitted&&h->capabilities_read&&cap_calls==3);
    for(unsigned i=0;i<3;i++)CHECK(h->capability_rc[i]==caps[i]);
    CHECK(h->cancellation_mode==CM_RETIRE_DRAIN&&!h->signal&&!h->qnn_sequence);forget_handle(h);
  }
  for(unsigned i=0;i<3;i++){
    NativeHandle *h=new_handle(CM_ABORT_SIGNAL);caps[0]=caps[1]=caps[2]=QNN_PROPERTY_SUPPORTED;caps[i]=QNN_PROPERTY_NOT_SUPPORTED;
    CHECK(!admit_cancellation_capabilities(h));CHECK(!h->cancellation_admitted&&h->cancellation_mode==CM_ABORT_SIGNAL);
    CHECK(!strcmp(h->error,"REQUIRED_ABORT_SIGNAL_UNSUPPORTED")&&h->last_rc==QNN_PROPERTY_NOT_SUPPORTED);forget_handle(h);
  }
  for(unsigned i=0;i<3;i++)for(unsigned error=0;error<2;error++){
    NativeHandle *h=new_handle(CM_RETIRE_DRAIN);caps[i]=error?QNN_COMMON_ERROR_GENERAL:QNN_PROPERTY_ERROR_UNKNOWN_KEY;
    CHECK(!admit_cancellation_capabilities(h));CHECK(!h->cancellation_admitted&&h->capabilities_read);
    CHECK(!strcmp(h->error,"SIGNAL_CAPABILITY_QUERY_REJECTED")&&h->last_rc==caps[i]);forget_handle(h);
  }
  NativeHandle *h=new_handle(CM_ABORT_SIGNAL);caps[0]=caps[1]=caps[2]=QNN_PROPERTY_SUPPORTED;
  CHECK(admit_cancellation_capabilities(h));CHECK(h->cancellation_mode==CM_ABORT_SIGNAL);forget_handle(h);
  h=new_handle(CM_ABORT_SIGNAL);h->api.signalTrigger=NULL;CHECK(!admit_cancellation_capabilities(h));CHECK(cap_calls==0);forget_handle(h);
  h=new_handle(CM_RETIRE_DRAIN);h->api.propertyHasCapability=NULL;CHECK(!admit_cancellation_capabilities(h));CHECK(cap_calls==0);forget_handle(h);
  h=new_handle((enum CancellationMode)99);CHECK(!admit_cancellation_capabilities(h));CHECK(cap_calls==0);
  CHECK(!begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));forget_handle(h);
}
static void custody_tests(void){
  for(unsigned mode=0;mode<3;mode++){
    NativeHandle *h=new_handle(mode?CM_RETIRE_DRAIN:CM_ABORT_SIGNAL);Snapshot s;
    if(mode==1){CHECK(admit_cancellation_capabilities(h));h->signal=(void *)(uintptr_t)1;}
    CHECK(begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));
    CHECK(!enter_qnn_call(h));CHECK(!h->qnn_sequence);CHECK(!finish_operation(h,0,&s));h->signal=NULL;forget_handle(h);
  }
  NativeHandle *h=new_handle(CM_RETIRE_DRAIN);Snapshot s;CHECK(admit_cancellation_capabilities(h));
  CHECK(begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));CHECK(enter_qnn_call(h));leave_qnn_call(h);
  CHECK(finish_operation(h,1,&s));CHECK(s.cancellation_mode==CM_RETIRE_DRAIN&&!s.cancel_requested&&s.qnn_returned);
  CHECK(final_delivery_guard(h,&s));Json j;CHECK(json_init(&j));common_json(&j,"step",1,NULL,&s);jp(&j,"}");
  expect_text(j.data,"hepta.hcsn-qnn-native-retire-drain.v1");expect_text(j.data,"qnn-htp-private-2.37-retire-drain");
  expect_text(j.data,"\"signal_abort_enabled\":false");expect_text(j.data,"\"deadline_guarantees_call_return\":false");free(j.data);
  char *cancel=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeCancel(&j_env,NULL,(jlong)h->id);
  expect_text(cancel,"\"cancel_drained\":true");expect_text(cancel,"\"in_flight_retire_and_drain_evidence\":false");free(cancel);
  CHECK(!final_delivery_guard(h,&s));CHECK(!begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));close_released(h);
}
static void active_retirement(int deadline_cause,int enter_call){
  NativeHandle *h=new_handle(CM_RETIRE_DRAIN);Snapshot s;resources(h);CHECK(admit_cancellation_capabilities(h));
  h->refs=1;CHECK(begin_operation(h,boot_ms()+(deadline_cause?30:1500),PH_READY,PH_EXECUTING));
  if(enter_call)CHECK(enter_qnn_call(h));
  Cancel c={.h=h};pthread_t thread;
  if(deadline_cause)wait_retired(h);
  CHECK(pthread_create(&thread,NULL,cancel_thread,&c)==0);wait_retired(h);
  CHECK(!atomic_load(&c.done));active_close_retained(h);CHECK(!operation_continue(h));
  if(!enter_call)CHECK(!enter_qnn_call(h));
  else {leave_qnn_call(h);CHECK(!atomic_load(&c.done));active_close_retained(h);}
  CHECK(!finish_operation(h,1,&s));CHECK(s.cancel_requested&&s.phase==PH_FAILED&&!s.active);
  CHECK(!h->watchdog_live&&!h->qnn_active&&!h->triggering&&!s.trigger_attempted);
  if(deadline_cause)CHECK(s.deadline_expired);
  CHECK(pthread_join(thread,NULL)==0);check_cancel_receipt(&c,enter_call);
  CHECK(!final_delivery_guard(h,&s));CHECK(!begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));
  CHECK(h->qnn_sequence==(uint64_t)enter_call);drop_reference(h);close_released(h);
  CHECK(atomic_load(&context_free_calls)==1&&atomic_load(&backend_free_calls)==1);
}
static void close_failure_test(void){
  NativeHandle *h=new_handle(CM_RETIRE_DRAIN);resources(h);
  char *text=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeCancel(&j_env,NULL,(jlong)h->id);
  expect_text(text,"\"cancel_drained\":true");free(text);context_free_failure=1;
  text=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&j_env,NULL,(jlong)h->id);
  expect_text(text,"\"all_released\":false");CHECK(registered_handle==h&&h->context&&h->backend&&h->cancel_requested);
  CHECK(atomic_load(&context_free_calls)==1&&atomic_load(&backend_free_calls)==0);free(text);
  CHECK(!begin_operation(h,boot_ms()+1000,PH_READY,PH_EXECUTING));context_free_failure=0;close_released(h);
  CHECK(atomic_load(&context_free_calls)==2&&atomic_load(&backend_free_calls)==1);
}
static void *wrong_close(void *arg){
  NativeHandle *h=arg;CHECK(Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&j_env,NULL,(jlong)h->id)==NULL);
  CHECK(pending_exception);return NULL;
}
static void owner_test(void){
  NativeHandle *h=new_handle(CM_RETIRE_DRAIN);resources(h);pthread_t t;
  CHECK(pthread_create(&t,NULL,wrong_close,h)==0);CHECK(pthread_join(t,NULL)==0);CHECK(registered_handle==h);check_no_release();
  close_released(h);
}
int main(void){
  alarm(20);CHECK(ensure_registry());capability_tests();custody_tests();
  active_retirement(0,1);active_retirement(1,1);active_retirement(0,0);close_failure_test();owner_test();
  printf("{\"schema\":\"hepta.qnn-retire-drain-host-control.v1\",\"passed\":true,\"assertions\":%u,"
    "\"actual_candidate_control_functions\":true,\"synthetic_qnn_callbacks\":true,\"synthetic_jni_strings\":true,"
    "\"qnn_runtime_loaded\":false,\"phone_operations\":0,\"app_runtime_qualified\":false}\n",atomic_load(&checks));
  return 0;
}
