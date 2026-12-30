/* Actual nativeClose/nativeSnapshot entry points with a synthetic JNI string
 * transport and synthetic resource-free callbacks. This is not an App run.
 */
#include "../source/hcsn_qnn_jni.c"
#include <assert.h>
#include <signal.h>
#include <stdatomic.h>
static _Thread_local int fake_exception;
static _Atomic unsigned assertions,free_calls;
#define T(x) do{atomic_fetch_add(&assertions,1);if(!(x)){fprintf(stderr,"FAIL %d %s\n",__LINE__,#x);exit(1);}}while(0)
static pthread_mutex_t barrier_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t barrier_cond=PTHREAD_COND_INITIALIZER;
static int block_snapshot,snapshot_entered,snapshot_release,close_seen;
static jboolean fake_ExceptionCheck(JNIEnv *env){(void)env;return fake_exception?JNI_TRUE:JNI_FALSE;}
static jclass fake_FindClass(JNIEnv *env,const char *name){(void)env;(void)name;return (jclass)(uintptr_t)1;}
static jint fake_ThrowNew(JNIEnv *env,jclass cls,const char *why){(void)env;(void)cls;(void)why;fake_exception=1;return 0;}
static void fake_DeleteLocalRef(JNIEnv *env,jobject ref){(void)env;(void)ref;}
static jstring fake_NewStringUTF(JNIEnv *env,const char *text){
  (void)env;
  pthread_mutex_lock(&barrier_mutex);
  if(block_snapshot&&strstr(text,"\"kind\":\"snapshot\"")){
    snapshot_entered=1;pthread_cond_broadcast(&barrier_cond);
    while(!snapshot_release)pthread_cond_wait(&barrier_cond,&barrier_mutex);
  }
  pthread_mutex_unlock(&barrier_mutex);return (jstring)strdup(text);
}
static const struct JNINativeInterface fake_table={
  .ExceptionCheck=fake_ExceptionCheck,.FindClass=fake_FindClass,.ThrowNew=fake_ThrowNew,
  .DeleteLocalRef=fake_DeleteLocalRef,.NewStringUTF=fake_NewStringUTF
};
static JNIEnv fake_env=&fake_table;
static int release_failure;
static Qnn_ErrorHandle_t fake_release_signal(Qnn_SignalHandle_t s){
  T(s!=(void *)0);atomic_fetch_add(&free_calls,1);return release_failure?QNN_SIGNAL_ERROR_SIGNAL_IN_USE:QNN_SUCCESS;
}
static NativeHandle *fixture(uint64_t id) {
  NativeHandle *h=calloc(1,sizeof(*h));T(h!=NULL);h->id=id;h->uid=getuid();h->pid=getpid();
  h->owner=pthread_self();h->owner_tid=this_tid();h->phase=PH_READY;
  h->deadline=boot_ms()+2000;h->op_deadline=h->deadline;h->started=boot_ms();
  h->signal=(void *)(uintptr_t)1;h->api.signalFree=fake_release_signal;
  registered_handle=h;fake_exception=0;release_failure=0;return h;
}
static jstring close_actual(uint64_t id){
  return Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&fake_env,NULL,(jlong)id);
}
static void *foreign_close(void *arg){
  uint64_t id=*(uint64_t *)arg;jstring s=close_actual(id);T(!s&&fake_exception);return NULL;
}
static void *snapshot_thread(void *arg){
  uint64_t id=*(uint64_t *)arg;jstring s=Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeSnapshot(&fake_env,NULL,(jlong)id);
  T(s&&!fake_exception);free((void *)s);return NULL;
}
static void *release_snapshot_thread(void *arg){
  NativeHandle *h=arg;
  for(;;){
    pthread_mutex_lock(&registry_mutex);int closing=h->closing;pthread_mutex_unlock(&registry_mutex);
    if(closing)break;struct timespec n={0,1000000};nanosleep(&n,NULL);
  }
  T(atomic_load(&free_calls)==0);
  pthread_mutex_lock(&barrier_mutex);close_seen=1;snapshot_release=1;pthread_cond_broadcast(&barrier_cond);pthread_mutex_unlock(&barrier_mutex);
  return NULL;
}
int main(void){
  alarm(10);T(ensure_registry());NativeHandle *h;pthread_t a,b;uint64_t id;char *receipt;
  h=fixture(10001);h->active=1;
  receipt=(char *)close_actual(h->id);T(receipt&&strstr(receipt,"\"passed\":false")&&registered_handle==h&&h->signal);
  T(atomic_load(&free_calls)==0&&h->refs==0&&!h->closing);free(receipt);h->active=0;
  id=h->id;T(pthread_create(&a,NULL,foreign_close,&id)==0);T(pthread_join(a,NULL)==0);
  T(registered_handle==h&&h->signal&&atomic_load(&free_calls)==0);
  release_failure=1;receipt=(char *)close_actual(id);T(receipt&&strstr(receipt,"\"all_released\":false"));
  T(registered_handle==h&&h->signal&&!h->closing&&h->refs==0);free(receipt);
  /* Fixture disposal does not free real QNN resources; only a fake pointer exists. */
  registered_handle=NULL;free(h);
  atomic_store(&free_calls,0);h=fixture(10002);id=h->id;
  block_snapshot=1;snapshot_entered=snapshot_release=close_seen=0;
  T(pthread_create(&a,NULL,snapshot_thread,&id)==0);
  pthread_mutex_lock(&barrier_mutex);while(!snapshot_entered)pthread_cond_wait(&barrier_cond,&barrier_mutex);pthread_mutex_unlock(&barrier_mutex);
  T(pthread_create(&b,NULL,release_snapshot_thread,h)==0);
  receipt=(char *)close_actual(id);
  T(receipt&&!fake_exception&&strstr(receipt,"\"all_released\":true")&&registered_handle==NULL);
  T(pthread_join(a,NULL)==0&&pthread_join(b,NULL)==0);
  T(close_seen&&atomic_load(&free_calls)==1);block_snapshot=0;
  printf("{\"case\":\"actual_close_entry_synthetic_free\",\"native_receipt\":%s}\n",receipt);free(receipt);
  fake_exception=0;T(Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeSnapshot(&fake_env,NULL,(jlong)id)==NULL&&fake_exception);
  h=fixture(10003);T(h->id!=id);fake_exception=0;T(close_actual(id)==NULL&&fake_exception&&registered_handle==h&&h->signal);
  registered_handle=NULL;free(h);
  printf("{\"schema\":\"hepta.qnn-app-host-jni-lifetime-test.v1\",\"passed\":true,\"assertions\":%u,"
         "\"synthetic_jni_transport\":true,\"synthetic_qnn_free_callbacks\":true,\"qnn_calls\":0,\"app_runtime_qualified\":false}\n",
         atomic_load(&assertions));return 0;
}
