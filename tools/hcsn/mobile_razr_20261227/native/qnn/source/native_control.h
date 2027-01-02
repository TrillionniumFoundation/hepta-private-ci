/* Process-local handle custody and cancellable synchronous QNN calls.
 * No signal, context or library may be freed while a call or trigger owns it.
 */
#ifndef HEPTA_QNN_CONTROL_H
#define HEPTA_QNN_CONTROL_H
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include "native_util.h"

#define MODEL_SHA "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced"
#define QNN_BUILD "v2.37.0.250724175447_124859"
/* Mode is immutable and chosen by a distinct JNI allocator, never capabilities. */
enum CancellationMode {CM_ABORT_SIGNAL=0,CM_RETIRE_DRAIN=1};
static int cancellation_mode_valid(enum CancellationMode m) {
  return m==CM_ABORT_SIGNAL||m==CM_RETIRE_DRAIN;
}
static const char *cancellation_mode_name(enum CancellationMode m) {
  return m==CM_ABORT_SIGNAL?"abort-signal":m==CM_RETIRE_DRAIN?"retire-and-drain":"invalid";
}
enum Phase {PH_ALLOCATED,PH_OPENING,PH_READY,PH_EXECUTING,PH_FAILED,PH_CLOSING,PH_CLOSED};
static const char *phase_name(enum Phase p) {
  static const char *names[]={"allocated","opening","ready","executing","failed","closing","closed"};
  return p<=PH_CLOSED?names[p]:"invalid";
}
typedef struct FullGraph FullGraph;
typedef struct {
  uint64_t id,call_id,deadline,op_deadline,started,finished;
  unsigned refs;
  uid_t uid;pid_t pid,owner_tid;pthread_t owner,watchdog;
  enum Phase phase;enum CancellationMode cancellation_mode;int cancellation_admitted;
  int active,closing,watchdog_live,watchdog_stop,cancel_requested,deadline_expired;
  int qnn_active,triggering,trigger_attempted,trigger_succeeded,qnn_returned,trigger_error;
  unsigned trigger_attempts;uint64_t qnn_sequence,trigger_sequence,trigger_rc;
  char native_dir[PATH_MAX],dsp_dir[PATH_MAX],paths[4][PATH_MAX],selinux[512];
  char previous_adsp[PATH_MAX],leased_adsp[PATH_MAX];int previous_adsp_present,environment_held;
  void *libraries[4];QNN_INTERFACE_VER_TYPE api;Qnn_ApiVersion_t api_version;
  Qnn_Version_t system_version;uint32_t backend_id;char build_id[160];
  Qnn_ErrorHandle_t capability_rc[3];int capabilities_read;
  Qnn_LogHandle_t log;Qnn_BackendHandle_t backend;Qnn_DeviceHandle_t device;
  Qnn_ContextHandle_t context;Qnn_GraphHandle_t graph;Qnn_ProfileHandle_t profile;
  Qnn_SignalHandle_t signal;FullGraph *construction;
  uint16_t half_weights[4092];char error[96],stage[96];uint64_t last_rc;
} NativeHandle;
typedef struct {
  uint64_t id,call_id,deadline,op_deadline,started,finished;
  uid_t uid;pid_t pid,owner_tid,caller_tid;enum Phase phase;enum CancellationMode cancellation_mode;
  int active,cancel_requested,deadline_expired,qnn_returned,trigger_attempted,trigger_succeeded;
  int triggering,trigger_error;unsigned trigger_attempts;uint64_t trigger_rc;
} Snapshot;
static pthread_mutex_t registry_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t registry_changed;
static pthread_once_t registry_once=PTHREAD_ONCE_INIT;
static int registry_condition_ok;
static void initialize_condition(void){pthread_condattr_t a;if(pthread_condattr_init(&a))return;
  if(!pthread_condattr_setclock(&a,CLOCK_MONOTONIC)&&!pthread_cond_init(&registry_changed,&a))registry_condition_ok=1;
  pthread_condattr_destroy(&a);}
static int ensure_registry(void){return pthread_once(&registry_once,initialize_condition)==0&&registry_condition_ok;}
static NativeHandle *registered_handle;
static uint64_t next_handle_id=1;
static _Thread_local NativeHandle *building_handle;

static uint64_t boot_ms(void) {
  struct timespec t;if(clock_gettime(CLOCK_BOOTTIME,&t))return 0;
  return (uint64_t)t.tv_sec*1000u+(uint64_t)t.tv_nsec/1000000u;
}
static uint64_t mono_ns(void) {
  struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
  return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}
static pid_t this_tid(void){return (pid_t)syscall(SYS_gettid);}
static void set_error(NativeHandle *h,const char *error,const char *stage,uint64_t rc) {
  if(!h->error[0]){snprintf(h->error,sizeof(h->error),"%s",error);
    snprintf(h->stage,sizeof(h->stage),"%s",stage?stage:"");h->last_rc=rc;}
}
static void take_snapshot_locked(NativeHandle *h,Snapshot *s,uint64_t finish) {
  memset(s,0,sizeof(*s));s->id=h->id;s->call_id=h->call_id;s->deadline=h->deadline;
  s->op_deadline=h->op_deadline;s->started=h->started;s->finished=finish;
  s->uid=h->uid;s->pid=h->pid;s->owner_tid=h->owner_tid;s->caller_tid=this_tid();
  s->phase=h->phase;s->active=h->active;s->cancel_requested=h->cancel_requested;
  s->deadline_expired=h->deadline_expired;s->qnn_returned=h->qnn_returned;
  s->trigger_attempted=h->trigger_attempted;s->trigger_succeeded=h->trigger_succeeded;
  s->triggering=h->triggering;s->trigger_attempts=h->trigger_attempts;s->trigger_rc=h->trigger_rc;
  s->trigger_error=h->trigger_error;s->cancellation_mode=h->cancellation_mode;
}
static void drop_reference(NativeHandle *h) {
  pthread_mutex_lock(&registry_mutex);
  if(h->refs)h->refs--;
  pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);
}
/* Only this watchdog invokes signalTrigger. A cancellation worker only marks
 * cancellation and drains it. This avoids concurrent triggers on one signal.
 * SIGNAL_IDLE may race just before graph entry; bounded 1 ms retries affect
 * only the abort request, never replay graphFinalize/graphExecute or inputs.
 */
static void *watch_deadline(void *arg) {
  NativeHandle *h=(NativeHandle *)arg;pthread_mutex_lock(&registry_mutex);
  while(!h->watchdog_stop){
    uint64_t now=boot_ms();
    if(!now||now>=h->op_deadline){h->deadline_expired=1;h->cancel_requested=1;}
    if(h->cancellation_mode==CM_ABORT_SIGNAL&&h->cancel_requested&&h->qnn_active&&h->signal&&!h->triggering&&
       h->trigger_sequence!=h->qnn_sequence){
      Qnn_SignalHandle_t signal=h->signal;uint64_t seq=h->qnn_sequence;
      h->triggering=1;h->trigger_attempted=1;h->trigger_attempts++;
      pthread_mutex_unlock(&registry_mutex);
      Qnn_ErrorHandle_t rc=h->api.signalTrigger(signal);
      pthread_mutex_lock(&registry_mutex);
      h->triggering=0;h->trigger_rc=(uint64_t)rc;
      if(rc==QNN_SUCCESS){h->trigger_succeeded=1;h->trigger_sequence=seq;}
      else if(rc!=QNN_SIGNAL_ERROR_SIGNAL_IDLE){h->trigger_error=1;h->trigger_sequence=seq;}
      pthread_cond_broadcast(&registry_changed);
    }
    if(h->watchdog_stop)break;
    if(h->cancellation_mode==CM_RETIRE_DRAIN&&h->cancel_requested){
      /* No abort exists here. Only the original call's real return and
       * finish_operation may stop this watchdog and permit resource release. */
      pthread_cond_broadcast(&registry_changed);
      while(!h->watchdog_stop)pthread_cond_wait(&registry_changed,&registry_mutex);
      continue;
    }
    struct timespec until;if(clock_gettime(CLOCK_MONOTONIC,&until)){h->cancel_requested=1;break;}
    until.tv_nsec+=1000000;if(until.tv_nsec>=1000000000){until.tv_sec++;until.tv_nsec-=1000000000;}
    (void)pthread_cond_timedwait(&registry_changed,&registry_mutex,&until);
  }
  pthread_mutex_unlock(&registry_mutex);return NULL;
}
static int operation_continue(NativeHandle *h) {
  pthread_mutex_lock(&registry_mutex);uint64_t now=boot_ms();
  if(!now||now>=h->op_deadline){h->deadline_expired=1;h->cancel_requested=1;}
  const char *adsp=h->environment_held?getenv("ADSP_LIBRARY_PATH"):NULL;
  int environment_ok=!h->environment_held||(adsp&&!strcmp(adsp,h->leased_adsp));
  int ok=environment_ok&&registered_handle==h&&h->active&&!h->closing&&!h->cancel_requested&&
    pthread_equal(h->owner,pthread_self())&&getuid()==h->uid&&geteuid()==h->uid;
  pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);
  if(!ok)set_error(h,"CANCELLED_OR_ORIGINAL_DEADLINE","operation_guard",0);
  return ok;
}
static int begin_operation(NativeHandle *h,uint64_t deadline,enum Phase expected,enum Phase active) {
  pthread_mutex_lock(&registry_mutex);uint64_t now=boot_ms();
  if(!cancellation_mode_valid(h->cancellation_mode)||!now||deadline<=now||deadline>h->deadline||h->deadline<=now||h->phase!=expected||
     h->active||h->closing||h->cancel_requested||!pthread_equal(h->owner,pthread_self())){
    pthread_mutex_unlock(&registry_mutex);set_error(h,"ADMISSION_REJECTED","operation_begin",0);return 0;
  }
  h->call_id++;h->op_deadline=deadline;h->started=now;h->finished=0;h->phase=active;
  h->active=1;h->watchdog_stop=0;h->qnn_active=0;h->qnn_returned=0;
  h->triggering=0;h->trigger_attempted=0;h->trigger_succeeded=0;h->trigger_attempts=0;
  h->trigger_rc=0;h->trigger_error=0;h->error[0]=0;h->stage[0]=0;h->last_rc=0;
  int rc=pthread_create(&h->watchdog,NULL,watch_deadline,h);
  if(rc){h->active=0;h->phase=PH_FAILED;pthread_mutex_unlock(&registry_mutex);
    set_error(h,"WATCHDOG_CREATE_FAILED","pthread_create",(uint64_t)rc);return 0;}
  h->watchdog_live=1;pthread_mutex_unlock(&registry_mutex);return 1;
}
static int enter_qnn_call(NativeHandle *h) {
  if(!operation_continue(h))return 0;
  pthread_mutex_lock(&registry_mutex);
  uint64_t now=boot_ms();if(!now||now>=h->op_deadline){h->cancel_requested=1;h->deadline_expired=1;}
  int signal_custody=h->cancellation_mode==CM_ABORT_SIGNAL?h->signal!=NULL:
    h->cancellation_mode==CM_RETIRE_DRAIN&&h->signal==NULL&&h->cancellation_admitted;
  if(h->cancel_requested||h->qnn_active||h->triggering||!signal_custody){
    pthread_mutex_unlock(&registry_mutex);set_error(h,"SIGNAL_CUSTODY_REJECTED","qnn_enter",0);return 0;}
  h->qnn_sequence++;h->qnn_active=1;h->qnn_returned=0;
  pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);return 1;
}
static void leave_qnn_call(NativeHandle *h) {
  pthread_mutex_lock(&registry_mutex);h->qnn_active=0;h->qnn_returned=1;
  pthread_cond_broadcast(&registry_changed);
  while(h->triggering)pthread_cond_wait(&registry_changed,&registry_mutex);
  pthread_mutex_unlock(&registry_mutex);
}
static int finish_operation(NativeHandle *h,int success,Snapshot *s) {
  pthread_mutex_lock(&registry_mutex);h->watchdog_stop=1;
  pthread_cond_broadcast(&registry_changed);int live=h->watchdog_live;pthread_mutex_unlock(&registry_mutex);
  int joined=!live||pthread_join(h->watchdog,NULL)==0;
  if(!joined){set_error(h,"WATCHDOG_JOIN_FAILED","pthread_join",0);success=0;}
  pthread_mutex_lock(&registry_mutex);if(joined)h->watchdog_live=0;
  uint64_t now=boot_ms();if(!now||now>=h->op_deadline){h->deadline_expired=1;h->cancel_requested=1;}
  success=success&&!h->cancel_requested&&!h->trigger_error&&!h->qnn_active&&!h->triggering;
  h->finished=now;h->active=0;h->phase=success?PH_READY:PH_FAILED;
  take_snapshot_locked(h,s,now);pthread_cond_broadcast(&registry_changed);pthread_mutex_unlock(&registry_mutex);
  if(!success&&!h->error[0])set_error(h,"CANCELLED_OR_ORIGINAL_DEADLINE","operation_finish",0);
  return success;
}

/* Call with a retained registry reference. Never called from an active owner. */
static int cancel_and_drain(NativeHandle *h,int *observed,int *observed_qnn,Snapshot *s) {
  pthread_mutex_lock(&registry_mutex);*observed=h->active;*observed_qnn=h->qnn_active;
  if(h->active&&pthread_equal(h->owner,pthread_self())){
    pthread_mutex_unlock(&registry_mutex);return -1;}
  h->cancel_requested=1;pthread_cond_broadcast(&registry_changed);
  while(h->active||h->triggering)pthread_cond_wait(&registry_changed,&registry_mutex);
  int drained=!h->watchdog_live&&!h->qnn_active&&!h->triggering;
  take_snapshot_locked(h,s,boot_ms());pthread_mutex_unlock(&registry_mutex);return drained;
}

static void event(const char *stage,Qnn_ErrorHandle_t rc) {
  if(building_handle&&rc!=QNN_SUCCESS)set_error(building_handle,"QNN_API_FAILED",stage,(uint64_t)rc);
}
static void failure(const char *stage,const char *why) {
  (void)why;if(building_handle)set_error(building_handle,"GRAPH_CONSTRUCTION_REJECTED",stage,0);
}
static int native_graph_continue(void){return building_handle&&operation_continue(building_handle);}
static void common_json(Json *j,const char *kind,int passed,const char *error,const Snapshot *s) {
  jp(j,"{\"schema\":");js(j,s->cancellation_mode==CM_RETIRE_DRAIN?
    "hepta.hcsn-qnn-native-retire-drain.v1":"hepta.hcsn-qnn-native.v1");jp(j,",\"kind\":");js(j,kind);
  jp(j,",\"cancellation_mode\":");js(j,cancellation_mode_name(s->cancellation_mode));
  jp(j,",\"signal_abort_enabled\":%s,\"deadline_guarantees_call_return\":false",jb(s->cancellation_mode==CM_ABORT_SIGNAL));
  jp(j,",\"passed\":%s,\"error\":",jb(passed));js(j,error&&error[0]?error:NULL);
  jp(j,",\"handle_id\":%" PRIu64 ",\"call_id\":%" PRIu64 ",\"uid\":%lu,\"euid\":%lu,\"pid\":%ld,"
       "\"owner_tid\":%ld,\"caller_tid\":%ld,\"task_deadline_ms\":%" PRIu64 ","
       "\"operation_deadline_ms\":%" PRIu64 ",\"started_ms\":%" PRIu64 ",\"finished_ms\":%" PRIu64 ",\"phase\":",
     s->id,s->call_id,(unsigned long)s->uid,(unsigned long)geteuid(),(long)s->pid,
     (long)s->owner_tid,(long)s->caller_tid,s->deadline,s->op_deadline,s->started,s->finished);
  js(j,phase_name(s->phase));
  jp(j,",\"cancel_requested\":%s,\"active_call\":%s,\"deadline_expired\":%s,"
       "\"compute\":\"npu\",\"provider\":\"%s\","
       "\"weights_sha256\":\"" MODEL_SHA "\",\"edit_epoch\":1,\"parameter_count\":4092,"
       "\"quantization\":\"fp32-weights-to-fp16-rne-stable-sigmoid-v1\","
       "\"clock\":\"CLOCK_BOOTTIME-ms\",\"model_state_committed\":false,\"action_dispatched\":false,"
       "\"cpu_fallback\":false,\"production_provider_qualified\":false",
     jb(s->cancel_requested),jb(s->active),jb(s->deadline_expired),
     s->cancellation_mode==CM_RETIRE_DRAIN?"qnn-htp-private-2.37-retire-drain":"qnn-htp-private-2.37");
}
#endif
