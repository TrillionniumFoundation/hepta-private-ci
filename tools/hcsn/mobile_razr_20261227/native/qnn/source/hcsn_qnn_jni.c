/* Isolated App-process candidate. No production registration and no fallback.
 * JNI uses the caller's ordinary ClassLoader namespace. No namespace escape,
 * shell execution, permission changes, input dispatch, or model-state commits.
 */
#define _GNU_SOURCE
#define _POSIX_C_SOURCE 200809L
#include <dlfcn.h>
#include <inttypes.h>
#include <jni.h>
#include <sys/stat.h>
#include "QnnInterface.h"
#include "QnnProperty.h"
#include "QnnSdkBuildId.h"
#include "HTP/QnnHtpCommon.h"
#include "HTP/QnnHtpProfile.h"
#include "System/QnnSystemInterface.h"
#include "native_control.h"
#include "expected_weights.h"
#include "full_graph_builder.h"
#include "native_backend.h"

static void throw_java(JNIEnv *env,const char *kind,const char *why) {
  if((*env)->ExceptionCheck(env))return;
  jclass cls=(*env)->FindClass(env,kind);if(cls){(*env)->ThrowNew(env,cls,why);(*env)->DeleteLocalRef(env,cls);}
}
static NativeHandle *acquire(JNIEnv *env,jlong id,int owner_only) {
  if(!ensure_registry()){throw_java(env,"java/lang/IllegalStateException","QNN_CONDITION_INITIALIZATION");return NULL;}
  pthread_mutex_lock(&registry_mutex);NativeHandle *h=registered_handle;
  if(!h||id<=0||h->id!=(uint64_t)id||h->closing||
     getuid()!=h->uid||geteuid()!=h->uid||getpid()!=h->pid||
     (owner_only&&!pthread_equal(h->owner,pthread_self()))){
    pthread_mutex_unlock(&registry_mutex);
    throw_java(env,"java/lang/IllegalStateException","QNN_HANDLE_OWNER_OR_LIFETIME");return NULL;}
  h->refs++;pthread_mutex_unlock(&registry_mutex);return h;
}
static int java_text(JNIEnv *env,jstring value,char *out,size_t cap) {
  if(!value)return 0;jsize bytes=(*env)->GetStringUTFLength(env,value);
  if(bytes<=0||(size_t)bytes>=cap)return 0;
  const char *s=(*env)->GetStringUTFChars(env,value,NULL);if(!s)return 0;
  int ok=1;for(jsize i=0;i<bytes;i++)if((unsigned char)s[i]<32||(unsigned char)s[i]>=127)ok=0;
  if(ok){memcpy(out,s,(size_t)bytes);out[bytes]=0;}
  (*env)->ReleaseStringUTFChars(env,value,s);return ok;
}
static int directory(JNIEnv *env,jstring value,char *out,size_t cap) {
  char raw[PATH_MAX];if(!java_text(env,value,raw,sizeof(raw))||raw[0]!='/'||strchr(raw,';')||strchr(raw,':'))return 0;
  char actual[PATH_MAX];struct stat st;
  if(!realpath(raw,actual)||stat(actual,&st)||!S_ISDIR(st.st_mode)||strlen(actual)>=cap)return 0;
  memcpy(out,actual,strlen(actual)+1);return 1;
}
static int library_origin_matches(NativeHandle *h,const void *symbol) {
  Dl_info i;memset(&i,0,sizeof(i));char path[PATH_MAX];
  if(!dladdr(symbol,&i)||!i.dli_fname||!realpath(i.dli_fname,path))return 0;
  char *slash=strrchr(path,'/');if(!slash||strcmp(slash+1,"libhepta_qnn_app.so"))return 0;
  *slash=0;return !strcmp(path,h->native_dir);
}
static void selinux_identity(NativeHandle *h) {
  FILE *f=fopen("/proc/self/attr/current","rb");if(!f)return;
  size_t n=fread(h->selinux,1,sizeof(h->selinux)-1,f);fclose(f);
  while(n&&(h->selinux[n-1]=='\n'||h->selinux[n-1]=='\r'))n--;h->selinux[n]=0;
}
static jstring json_to_java(JNIEnv *env,Json *j) {
  if(!j->ok){throw_java(env,"java/lang/OutOfMemoryError","QNN_EVIDENCE_BOUND_OR_ALLOCATION");return NULL;}
  return (*env)->NewStringUTF(env,j->data);
}
static int final_delivery_guard(NativeHandle *h,const Snapshot *s) {
  pthread_mutex_lock(&registry_mutex);uint64_t now=boot_ms();
  int ok=registered_handle==h&&!h->cancel_requested&&!h->closing&&!h->active&&
      now&&now<s->op_deadline&&now<h->deadline&&pthread_equal(h->owner,pthread_self());
  if(!now||now>=s->op_deadline){h->cancel_requested=1;h->deadline_expired=1;}
  pthread_mutex_unlock(&registry_mutex);return ok;
}

/* A separate future Java factory/decoder must explicitly request the new
 * allocator. Strict allocation never changes mode after a failed probe. */
static jlong allocate_mode(
 JNIEnv *env,jstring native_dir,jstring dsp_dir,jfloatArray weights,
 jstring checkpoint,jlong epoch,jint expected_uid,jlong deadline,
 enum CancellationMode mode,const void *origin_symbol) {
#ifndef __ANDROID__
  (void)native_dir;(void)dsp_dir;(void)weights;(void)checkpoint;(void)epoch;(void)expected_uid;(void)deadline;(void)mode;(void)origin_symbol;
  throw_java(env,"java/lang/IllegalStateException","ANDROID_APP_PROCESS_REQUIRED");return 0;
#else
  if(!ensure_registry()){throw_java(env,"java/lang/IllegalStateException","QNN_CONDITION_INITIALIZATION");return 0;}
  if(!cancellation_mode_valid(mode)||sizeof(float)!=4||expected_uid<10000||getuid()!=(uid_t)expected_uid||geteuid()!=(uid_t)expected_uid||
     ((unsigned)expected_uid%100000u)<10000u||epoch!=1||deadline<=0||(uint64_t)deadline<=boot_ms()||
     !weights||(*env)->GetArrayLength(env,weights)!=4092){
    throw_java(env,"java/lang/IllegalArgumentException","QNN_ALLOCATION_IDENTITY_OR_SHAPE");return 0;}
  NativeHandle *h=(NativeHandle *)calloc(1,sizeof(*h));
  if(!h){throw_java(env,"java/lang/OutOfMemoryError","QNN_HANDLE_ALLOCATION");return 0;}
  char hash[65];int ok=java_text(env,checkpoint,hash,sizeof(hash))&&!strcmp(hash,MODEL_SHA)&&
     directory(env,native_dir,h->native_dir,sizeof(h->native_dir))&&
     directory(env,dsp_dir,h->dsp_dir,sizeof(h->dsp_dir));
  if(ok)ok=library_origin_matches(h,origin_symbol);
  float original[4092];
  if(ok){(*env)->GetFloatArrayRegion(env,weights,0,4092,original);ok=!(*env)->ExceptionCheck(env);}
  if(ok)for(unsigned i=0;i<4092;i++){
    if(float_bits(original[i])!=EXPECTED_WEIGHT_BITS[i]||!isfinite(original[i])){ok=0;break;}
    h->half_weights[i]=float_to_half_rne(original[i]);if(!isfinite(half_to_float(h->half_weights[i]))){ok=0;break;}
  }
  if(!ok){free(h);throw_java(env,"java/lang/IllegalArgumentException","QNN_EXACT_CHECKPOINT_OR_APP_LIBRARY_PATH");return 0;}
  h->cancellation_mode=mode;h->uid=getuid();h->pid=getpid();h->owner_tid=this_tid();h->owner=pthread_self();
  h->deadline=(uint64_t)deadline;h->op_deadline=h->deadline;h->started=boot_ms();h->phase=PH_ALLOCATED;
  selinux_identity(h);
  pthread_mutex_lock(&registry_mutex);
  if(registered_handle||!h->started||h->started>=h->deadline||next_handle_id>INT64_MAX){
    pthread_mutex_unlock(&registry_mutex);free(h);
    throw_java(env,"java/lang/IllegalStateException","QNN_PROCESS_LEASE_OR_DEADLINE");return 0;}
  h->id=next_handle_id++;registered_handle=h;pthread_mutex_unlock(&registry_mutex);
  return (jlong)h->id;
#endif
}

JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeAllocate(
 JNIEnv *env,jclass cls,jstring native_dir,jstring dsp_dir,jfloatArray weights,
 jstring checkpoint,jlong epoch,jint expected_uid,jlong deadline) {
  (void)cls;return allocate_mode(env,native_dir,dsp_dir,weights,checkpoint,epoch,expected_uid,deadline,
    CM_ABORT_SIGNAL,(const void *)(uintptr_t)&Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeAllocate);
}
JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeAllocateRetireAndDrain(
 JNIEnv *env,jclass cls,jstring native_dir,jstring dsp_dir,jfloatArray weights,
 jstring checkpoint,jlong epoch,jint expected_uid,jlong deadline) {
  (void)cls;return allocate_mode(env,native_dir,dsp_dir,weights,checkpoint,epoch,expected_uid,deadline,
    CM_RETIRE_DRAIN,(const void *)(uintptr_t)&Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeAllocateRetireAndDrain);
}

JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeOpen(JNIEnv *env,jclass cls,jlong id,jlong deadline) {
  (void)cls;NativeHandle *h=acquire(env,id,1);if(!h)return NULL;
  ProfileEvidence profile;memset(&profile,0,sizeof(profile));Snapshot s;double finalize_ms=0;
  int began=deadline>0&&begin_operation(h,(uint64_t)deadline,PH_ALLOCATED,PH_OPENING);
  if(!began)set_error(h,"ADMISSION_REJECTED","open_admission",0);
  int passed=began&&open_graph(h,&profile,&finalize_ms);
  if(began)passed=finish_operation(h,passed,&s);
  else {pthread_mutex_lock(&registry_mutex);take_snapshot_locked(h,&s,boot_ms());pthread_mutex_unlock(&registry_mutex);}
  if(passed&&!final_delivery_guard(h,&s)){passed=0;set_error(h,"RESULT_DELIVERY_DEADLINE_OR_CANCEL","open_return",0);}
  Json j;json_init(&j);common_json(&j,"open",passed,h->error,&s);runtime_json(&j,h);
  jp(&j,",\"graph_nodes\":%u,\"graph_tensors\":%u,\"host_finalize_ms\":%.9g,\"finalize_profile\":",
     h->construction?h->construction->nodes:0,h->construction?h->construction->count:0,finalize_ms);append_profile(&j,&profile);jp(&j,"}");
  jstring result=json_to_java(env,&j);
  if(passed&&!final_delivery_guard(h,&s)){result=NULL;throw_java(env,"java/lang/IllegalStateException","QNN_OPEN_DELIVERY_EXPIRED_OR_CANCELLED");}
  free(j.data);free(profile.json.data);drop_reference(h);return result;
}

JNIEXPORT jobject JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeStep(
 JNIEnv *env,jclass cls,jlong id,jfloatArray feature_array,jfloatArray parent_array,jlong deadline) {
  (void)cls;NativeHandle *h=acquire(env,id,1);if(!h)return NULL;
  float features[32],parent[64],values[92];uint16_t input[32],state[64],next[64],heads[28];
  if(!feature_array||!parent_array||(*env)->GetArrayLength(env,feature_array)!=32||
     (*env)->GetArrayLength(env,parent_array)!=64){
    drop_reference(h);throw_java(env,"java/lang/IllegalArgumentException","QNN_STEP_SHAPE");return NULL;}
  (*env)->GetFloatArrayRegion(env,feature_array,0,32,features);
  if(!(*env)->ExceptionCheck(env))(*env)->GetFloatArrayRegion(env,parent_array,0,64,parent);
  if((*env)->ExceptionCheck(env)){drop_reference(h);return NULL;}
  if(!unit_values(features,32)||!unit_values(parent,64)||float_bits(features[31])!=UINT32_C(0x3f800000)){
    drop_reference(h);throw_java(env,"java/lang/IllegalArgumentException","QNN_STEP_FINITE_UNIT_OR_BIAS");return NULL;}
  for(unsigned i=0;i<32;i++)input[i]=float_to_half_rne(features[i]);
  for(unsigned i=0;i<64;i++){state[i]=float_to_half_rne(parent[i]);next[i]=0x7e00;}
  for(unsigned i=0;i<28;i++)heads[i]=0x7e00;
  ProfileEvidence profile;memset(&profile,0,sizeof(profile));Snapshot s;
  int began=deadline>0&&begin_operation(h,(uint64_t)deadline,PH_READY,PH_EXECUTING),passed=0,executed=0;
  uint64_t execute_rc=0;double execute_ms=0;
  if(!began)set_error(h,"ADMISSION_REJECTED","step_admission",0);
  if(began){
    const char *adsp=getenv("ADSP_LIBRARY_PATH");
    if(!h->environment_held||!adsp||strcmp(adsp,h->leased_adsp)||!matching_loaded_libraries(h)){
      set_error(h,"RUNTIME_LEASE_CHANGED","step_runtime",0);goto step_done;}
    if(!operation_continue(h)||!qnn_check(h,"execute_profile_create",
        h->api.profileCreate(h->backend,QNN_PROFILE_LEVEL_BASIC,&h->profile))||!h->profile)goto step_done;
    Qnn_Tensor_t ins[3]={h->construction->tensors[h->construction->features],
      h->construction->tensors[h->construction->state_b],h->construction->tensors[h->construction->state_a]};
    Qnn_Tensor_t outs[3]={h->construction->tensors[h->construction->next_b],
      h->construction->tensors[h->construction->next_a],h->construction->tensors[h->construction->heads]};
    ins[0].v1.clientBuf=(Qnn_ClientBuffer_t){input,sizeof(input)};
    ins[1].v1.clientBuf=(Qnn_ClientBuffer_t){state,64};
    ins[2].v1.clientBuf=(Qnn_ClientBuffer_t){state+32,64};
    outs[0].v1.clientBuf=(Qnn_ClientBuffer_t){next,64};
    outs[1].v1.clientBuf=(Qnn_ClientBuffer_t){next+32,64};
    outs[2].v1.clientBuf=(Qnn_ClientBuffer_t){heads,sizeof(heads)};
    if(!enter_qnn_call(h))goto step_done;
    uint64_t start=mono_ns();
    Qnn_ErrorHandle_t rc=h->api.graphExecute(h->graph,ins,3,outs,3,h->profile,h->signal);
    uint64_t end=mono_ns();leave_qnn_call(h);executed=1;execute_rc=(uint64_t)rc;
    execute_ms=(double)(end-start)/1e6;
    passed=qnn_check(h,"graph_execute",rc)&&start&&end>=start;
    if(!collect_profile(h,&profile,1))passed=0;
    if(passed){
      for(unsigned i=0;i<64;i++)values[i]=half_to_float(next[i]);
      for(unsigned i=0;i<28;i++)values[64+i]=half_to_float(heads[i]);
      if(!unit_values(values,64))passed=0;
      for(unsigned i=64;i<92;i++)if(!isfinite(values[i]))passed=0;
      if(!passed)set_error(h,"NPU_OUTPUT_DOMAIN_REJECTED","step_outputs",0);
    }
step_done:
    if(!free_profile(h))passed=0;
    passed=finish_operation(h,passed,&s);
  }else{pthread_mutex_lock(&registry_mutex);take_snapshot_locked(h,&s,boot_ms());pthread_mutex_unlock(&registry_mutex);}
  if(passed&&!final_delivery_guard(h,&s)){passed=0;set_error(h,"RESULT_DELIVERY_DEADLINE_OR_CANCEL","step_return",0);}
  Json j;json_init(&j);common_json(&j,"step",passed,h->error,&s);runtime_json(&j,h);
  jp(&j,",\"features_f32_le_hex\":");float_hex(&j,features,32);
  jp(&j,",\"parent_f32_le_hex\":");float_hex(&j,parent,64);
  jp(&j,",\"values_f32_le_hex\":");float_hex(&j,values,passed?92:0);
  jp(&j,",\"graph_execute_rc\":");if(executed)jp(&j,"%" PRIu64,execute_rc);else jp(&j,"null");
  jp(&j,",\"host_execute_ms\":%.9g,\"deadline_satisfied\":%s,\"cancelled_result\":%s,"
        "\"npu_graph_executed\":%s,\"execute_profile\":",execute_ms,jb(passed&&!s.deadline_expired),
        jb(s.cancel_requested),jb(executed&&execute_rc==0));append_profile(&j,&profile);jp(&j,"}");
  jstring evidence=json_to_java(env,&j);jfloatArray array=NULL;jobject result=NULL;
  if(evidence){array=(*env)->NewFloatArray(env,passed?92:0);
    if(array&&passed)(*env)->SetFloatArrayRegion(env,array,0,92,values);}
  if(array&&!(*env)->ExceptionCheck(env)){
    jclass type=(*env)->FindClass(env,"org/trillionnium/hepta/hcsn/HcsnQnnNative$NativeStep");
    if(type){jmethodID ctor=(*env)->GetMethodID(env,type,"<init>","([FLjava/lang/String;)V");
      if(ctor)result=(*env)->NewObject(env,type,ctor,array,evidence);(*env)->DeleteLocalRef(env,type);}
  }
  if(passed&&!final_delivery_guard(h,&s)){result=NULL;throw_java(env,"java/lang/IllegalStateException","QNN_STEP_DELIVERY_EXPIRED_OR_CANCELLED");}
  if(array)(*env)->DeleteLocalRef(env,array);if(evidence)(*env)->DeleteLocalRef(env,evidence);
  free(j.data);free(profile.json.data);drop_reference(h);return result;
}

JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeCancel(JNIEnv *env,jclass cls,jlong id) {
  (void)cls;NativeHandle *h=acquire(env,id,0);if(!h)return NULL;
  uint64_t started=boot_ms();Snapshot s;
  int observed=0,observed_qnn=0;
  int drained=cancel_and_drain(h,&observed,&observed_qnn,&s);
  if(drained<0){drop_reference(h);throw_java(env,"java/lang/IllegalStateException","QNN_CANCEL_CANNOT_DRAIN_OWN_ACTIVE_CALL");return NULL;}
  int passed=drained&&!s.trigger_error;
  Json j;json_init(&j);common_json(&j,"cancel",passed,passed?NULL:"CANCEL_DRAIN_OR_TRIGGER_FAILED",&s);
  jp(&j,",\"cancel_started_ms\":%" PRIu64 ",\"cancel_finished_ms\":%" PRIu64 ",\"signal_trigger_rc\":",started,s.finished);
  if(s.trigger_attempted)jp(&j,"%" PRIu64,s.trigger_rc);else jp(&j,"null");
  jp(&j,",\"signal_trigger_attempted\":%s,\"signal_trigger_attempts\":%u,"
        "\"signal_trigger_succeeded\":%s,\"active_call_observed\":%s,\"active_qnn_call_observed\":%s,"
        "\"qnn_call_returned\":%s,\"call_returned\":%s,\"cancel_drained\":%s,"
        "\"in_flight_abort_evidence\":%s,\"in_flight_retire_and_drain_evidence\":%s,\"permanently_retired\":true}",
        jb(s.trigger_attempted),s.trigger_attempts,jb(s.trigger_succeeded),jb(observed),jb(observed_qnn),
        jb(s.qnn_returned),jb(!s.active),jb(drained),
        jb(s.cancellation_mode==CM_ABORT_SIGNAL&&observed_qnn&&s.trigger_succeeded&&s.qnn_returned&&drained),
        jb(s.cancellation_mode==CM_RETIRE_DRAIN&&observed_qnn&&s.qnn_returned&&drained&&!s.trigger_attempted));
  jstring result=json_to_java(env,&j);free(j.data);drop_reference(h);return result;
}

typedef struct {int64_t signal,profile,context,device,backend,log,libraries[4],environment;} Cleanup;
static int cleanup_resources(NativeHandle *h,Cleanup *c) {
  /* A deadline/retirement never permits release while the original call lives. */
  pthread_mutex_lock(&registry_mutex);
  int busy=h->active||h->watchdog_live||h->triggering||h->qnn_active;
  pthread_mutex_unlock(&registry_mutex);
  if(busy){set_error(h,"ACTIVE_NATIVE_RESOURCE_RETAINED","cleanup_guard",0);return 0;}
#define FREE_RES(field,expr) do{if(h->field){Qnn_ErrorHandle_t rc=(expr);c->field=(int64_t)rc; \
  if(rc!=QNN_SUCCESS){set_error(h,"RESOURCE_RELEASE_FAILED",#field,(uint64_t)rc);return 0;}h->field=NULL;}}while(0)
  FREE_RES(profile,h->api.profileFree(h->profile));
  FREE_RES(signal,h->api.signalFree(h->signal));
  FREE_RES(context,h->api.contextFree(h->context,NULL));
  h->graph=NULL;free(h->construction);h->construction=NULL;
  FREE_RES(device,h->api.deviceFree(h->device));
  FREE_RES(backend,h->api.backendFree(h->backend));
  FREE_RES(log,h->api.logFree(h->log));
#undef FREE_RES
  for(int i=3;i>=0;i--)if(h->libraries[i]){
    c->libraries[i]=dlclose(h->libraries[i]);
    if(c->libraries[i]!=0){set_error(h,"LIBRARY_RELEASE_FAILED",library_names[i],0);return 0;}h->libraries[i]=NULL;
  }
  if(h->environment_held){
    const char *now=getenv("ADSP_LIBRARY_PATH");
    if(!now||strcmp(now,h->leased_adsp)){set_error(h,"ENVIRONMENT_CUSTODY_CHANGED","environment_restore",0);return 0;}
    c->environment=h->previous_adsp_present?setenv("ADSP_LIBRARY_PATH",h->previous_adsp,1):unsetenv("ADSP_LIBRARY_PATH");
    if(c->environment){set_error(h,"ENVIRONMENT_RESTORE_FAILED","environment_restore",0);return 0;}
    h->environment_held=0;
  }
  return !h->active&&!h->watchdog_live&&!h->triggering&&!h->qnn_active;
}
static void cleanup_rc(Json *j,int64_t rc){if(rc<0)jp(j,"null");else jp(j,"%" PRId64,rc);}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(JNIEnv *env,jclass cls,jlong id) {
  (void)cls;NativeHandle *h=acquire(env,id,1);if(!h)return NULL;
  uint64_t started=boot_ms();Snapshot s;Cleanup c;memset(&c,0xff,sizeof(c));
  pthread_mutex_lock(&registry_mutex);
  if(h->active||h->watchdog_live||h->triggering||h->qnn_active){
    take_snapshot_locked(h,&s,boot_ms());pthread_mutex_unlock(&registry_mutex);
    Json j;json_init(&j);common_json(&j,"close",0,"ACTIVE_NATIVE_RESOURCE_RETAINED",&s);
    jp(&j,",\"cleanup\":{\"all_released\":false,\"active_call_returned\":false,\"cancel_drained\":false,\"resources\":{}}}");
    jstring result=json_to_java(env,&j);free(j.data);drop_reference(h);return result;
  }
  h->closing=1;h->phase=PH_CLOSING;
  while(h->refs>1)pthread_cond_wait(&registry_changed,&registry_mutex);
  pthread_mutex_unlock(&registry_mutex);
  h->error[0]=0;h->stage[0]=0;h->last_rc=0;int passed=cleanup_resources(h,&c);
  pthread_mutex_lock(&registry_mutex);h->phase=passed?PH_CLOSED:PH_FAILED;
  take_snapshot_locked(h,&s,boot_ms());s.started=started;pthread_mutex_unlock(&registry_mutex);
  Json j;json_init(&j);common_json(&j,"close",passed,h->error,&s);
  jp(&j,",\"cleanup\":{\"all_released\":%s,\"active_call_returned\":true,\"cancel_drained\":true,\"resources\":{",jb(passed));
#define CLEAN_FIELD(name) jp(&j,"\"" #name "\":");cleanup_rc(&j,c.name);jp(&j,",")
  CLEAN_FIELD(signal);CLEAN_FIELD(profile);CLEAN_FIELD(context);CLEAN_FIELD(device);CLEAN_FIELD(backend);CLEAN_FIELD(log);
#undef CLEAN_FIELD
  jp(&j,"\"libraries\":[");for(unsigned i=0;i<4;i++){if(i)jp(&j,",");cleanup_rc(&j,c.libraries[i]);}
  jp(&j,"],\"environment\":");cleanup_rc(&j,c.environment);jp(&j,"}}}");
  jstring result=json_to_java(env,&j);free(j.data);
  pthread_mutex_lock(&registry_mutex);
  if(passed&&result&&!(*env)->ExceptionCheck(env)&&registered_handle==h&&h->refs==1){
    registered_handle=NULL;h->refs=0;pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);free(h);return result;}
  h->closing=0;h->phase=PH_FAILED;pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);
  drop_reference(h);return result;
}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeSnapshot(JNIEnv *env,jclass cls,jlong id) {
  (void)cls;NativeHandle *h=acquire(env,id,0);if(!h)return NULL;Snapshot s;int qnn_active,watchdog_live;
  pthread_mutex_lock(&registry_mutex);take_snapshot_locked(h,&s,boot_ms());qnn_active=h->qnn_active;watchdog_live=h->watchdog_live;
  pthread_mutex_unlock(&registry_mutex);Json j;json_init(&j);common_json(&j,"snapshot",1,NULL,&s);
  jp(&j,",\"qnn_call_active\":%s,\"watchdog_live\":%s,\"signal_triggering\":%s,"
        "\"signal_trigger_attempted\":%s,\"read_only\":true,\"grants_authority\":false}",
        jb(qnn_active),jb(watchdog_live),jb(s.triggering),jb(s.trigger_attempted));
  jstring result=json_to_java(env,&j);free(j.data);drop_reference(h);return result;
}
JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *vm,void *reserved) {
  (void)vm;(void)reserved;return JNI_VERSION_1_6;
}
