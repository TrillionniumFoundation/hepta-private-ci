/* Isolated caller-owned QNN 2.37 HTP context; no loader, CPU fallback or App registration. */
#define _GNU_SOURCE
#include <stdbool.h>
#include "lsq_qnn_bank.h"
#include "htpa_scope.h"
#include "QnnOpDef.h"
#include "QnnSdkBuildId.h"
#include "HTP/QnnHtpProfile.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <limits.h>
#include "lsq_half.h"
#include "lsq_output_guard.h"
#ifndef LSQ_CLOCK_NS
static uint64_t lsq_real_clock_ns(void) {
 struct timespec t;if(clock_gettime(CLOCK_BOOTTIME,&t)||t.tv_sec<0)return 0;
 return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}
#define LSQ_CLOCK_NS lsq_real_clock_ns
#endif
typedef struct {
 Qnn_GraphHandle_t graph;
 Qnn_Tensor_t tensor[4];
 uint32_t dims[4][4];
 char names[4][56],graph_name[56],node_name[56];
 void *weight,*bias;
 unsigned rows,cols;
} LsqGraph;
struct LsqBank {
 QNN_INTERFACE_VER_TYPE api;
 Qnn_BackendHandle_t backend;
 Qnn_DeviceHandle_t device;
 Qnn_ContextHandle_t context;
 Qnn_ProfileHandle_t profile;
 LsqControl *control;
 LsqPrecision precision;
 LsqGraph graphs[12]; /* eleven model graphs plus one precision probe */
 LsqDenseReceipt last;
 uint64_t receipt_sequence;
 LsqFailure failure;
 unsigned graph_count;
 int closed,cleanup_known;
};
static int record_failure(LsqBank *b,const char *stage,unsigned slot,int code,int raw_present,uint64_t raw) {
 if(b&&!b->failure.recorded){
  b->failure.recorded=1;b->failure.code=code;b->failure.slot=slot;b->failure.requested_profile=b->precision;
  b->failure.qnn_rc_present=raw_present;b->failure.qnn_rc=raw;
  snprintf(b->failure.stage,sizeof(b->failure.stage),"%s",stage);
 }
 return code;
}
static int qnn_ok(LsqBank *b,const char *stage,unsigned slot,Qnn_ErrorHandle_t rc) {
 if(rc==QNN_SUCCESS)return 1;record_failure(b,stage,slot,LSQ_QNN_FAILURE,1,rc);return 0;
}
static int cleanup_ok(LsqBank *b,const char *stage,Qnn_ErrorHandle_t rc) {
 if(rc==QNN_SUCCESS)return 1;
 if(!b->failure.cleanup_failure_recorded){
  b->failure.cleanup_failure_recorded=1;b->failure.cleanup_qnn_rc=rc;
  snprintf(b->failure.cleanup_stage,sizeof(b->failure.cleanup_stage),"%s",stage);
 }
 record_failure(b,stage,UINT_MAX,LSQ_CLEANUP_PENDING,1,rc);return 0;
}
static pid_t thread_id(void){return (pid_t)syscall(SYS_gettid);}
static int id_ok(const char *s) {
 if(!s||strnlen(s,65)!=64)return 0;for(unsigned i=0;i<64;i++)if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))return 0;return 1;
}
static int owner(const LsqControl *c){return c&&atomic_load_explicit(&c->initialized,memory_order_acquire)&&c->owner_pid==getpid()&&c->owner_tid==thread_id();}
static int current_at(LsqControl *c,uint64_t d,uint64_t n) {
 return owner(c)&&!atomic_load_explicit(&c->retired,memory_order_acquire)&&n&&d&&d<=c->task_deadline_ns&&n<d&&htpa_scope_current(d);
}
static int current_unlocked(LsqControl *c,uint64_t d) {return current_at(c,d,LSQ_CLOCK_NS());}
int lsq_control_init(LsqControl *c,const char *id,uint64_t deadline) {
 uint64_t now=LSQ_CLOCK_NS();if(!c||!id_ok(id)||!now||deadline<=now)return LSQ_ARGUMENT;
 memset(c,0,sizeof(*c));if(pthread_mutex_init(&c->publication,NULL))return LSQ_ARGUMENT;
 atomic_init(&c->retired,0);atomic_init(&c->retire_entries,0);atomic_init(&c->initialized,0);c->owner_pid=getpid();c->owner_tid=thread_id();c->task_deadline_ns=deadline;
 memcpy(c->runtime_core,id,65);atomic_store_explicit(&c->initialized,1,memory_order_release);return LSQ_OK;
}
/* A retire entrant holds a reference before touching the publication mutex.
 * Closing the gate rejects late entrants before the owner destroys that mutex. */
#define LSQ_RETIRE_CLOSED (UINT32_C(1)<<31)
void lsq_control_retire(LsqControl *c) {
 if(!c||!atomic_load_explicit(&c->initialized,memory_order_acquire))return;
 unsigned refs=atomic_load_explicit(&c->retire_entries,memory_order_acquire);
 for(;;){
  if((refs&LSQ_RETIRE_CLOSED)||refs==LSQ_RETIRE_CLOSED-1)return;
  if(atomic_compare_exchange_weak_explicit(&c->retire_entries,&refs,refs+1,memory_order_acq_rel,memory_order_acquire))break;
 }
 pthread_mutex_lock(&c->publication);atomic_store_explicit(&c->retired,1,memory_order_release);pthread_mutex_unlock(&c->publication);
 atomic_fetch_sub_explicit(&c->retire_entries,1,memory_order_release);
}
static int close_retire_gate_locked(LsqControl *c) {
 unsigned expected=0;
 return atomic_compare_exchange_strong_explicit(&c->retire_entries,&expected,LSQ_RETIRE_CLOSED,memory_order_acq_rel,memory_order_acquire);
}
int lsq_control_destroy(LsqControl *c) {
 if(!owner(c))return LSQ_WRONG_THREAD;
 pthread_mutex_lock(&c->publication);
 if(c->active_calls||c->live_banks||!close_retire_gate_locked(c)){pthread_mutex_unlock(&c->publication);return LSQ_CLEANUP_PENDING;}
 atomic_store(&c->retired,1);atomic_store_explicit(&c->initialized,0,memory_order_release);pthread_mutex_unlock(&c->publication);
 return pthread_mutex_destroy(&c->publication)?LSQ_CLEANUP_PENDING:LSQ_OK;
}
static int scope(LsqBank *b,uint64_t d) {
 return b&&!b->closed&&current_unlocked(b->control,d);
}
static int begin_call(LsqBank *b,uint64_t d) {
 if(!b||!owner(b->control))return LSQ_WRONG_THREAD;
 LsqControl *c=b->control;pthread_mutex_lock(&c->publication);
 if(!scope(b,d)||c->active_calls){pthread_mutex_unlock(&c->publication);return LSQ_RETIRED_OR_DEADLINE;}
 c->active_calls++;pthread_mutex_unlock(&c->publication);return LSQ_OK;
}
static void end_call(LsqBank *b) {
 pthread_mutex_lock(&b->control->publication);b->control->active_calls--;pthread_mutex_unlock(&b->control->publication);
}
static int api_complete(const QNN_INTERFACE_VER_TYPE *a) {
 return a->backendGetBuildId&&a->contextCreate&&a->contextFree&&a->graphCreate&&a->tensorCreateGraphTensor&&
 a->backendValidateOpConfig&&a->graphAddNode&&a->graphFinalize&&a->graphExecute&&
 a->profileCreate&&a->profileFree&&a->profileGetEvents&&a->profileGetEventData&&a->profileGetSubEvents;
}
static int create_tensor(LsqBank *b,LsqGraph *g,unsigned index,Qnn_TensorType_t kind,
                         unsigned rank,unsigned d0,unsigned d1,void *data,unsigned bytes,uint64_t deadline) {
 if(index>=4||(kind==QNN_TENSOR_TYPE_STATIC)!=(data!=NULL)||(!data&&bytes))return LSQ_ARGUMENT;
 if(!scope(b,deadline))return record_failure(b,"tensor_scope",(unsigned)(g-b->graphs),LSQ_RETIRED_OR_DEADLINE,0,0);
 g->dims[index][0]=1;g->dims[index][1]=1;
 g->dims[index][2]=rank==1?1:d0;g->dims[index][3]=rank==1?d0:d1;
 Qnn_Tensor_t t=QNN_TENSOR_INIT;
 t.v1.name=g->names[index];t.v1.type=kind;t.v1.dataType=QNN_DATATYPE_FLOAT_32;
 t.v1.rank=4;t.v1.dimensions=g->dims[index];t.v1.memType=QNN_TENSORMEMTYPE_RAW;
 t.v1.clientBuf.data=data;t.v1.clientBuf.dataSize=bytes;
 Qnn_ErrorHandle_t rc=b->api.tensorCreateGraphTensor(g->graph,&t);
 if(!qnn_ok(b,"tensor_create",(unsigned)(g-b->graphs),rc))return LSQ_QNN_FAILURE;
 g->tensor[index]=t;return LSQ_OK;
}
static int build_graph(LsqBank *b,unsigned slot,uint64_t deadline) {
 const float *w,*bias;unsigned rows,cols;
 if(lsq_parameter(slot,&w,&bias,&rows,&cols))return LSQ_ARGUMENT;
 if(!scope(b,deadline))return record_failure(b,"graph_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 LsqGraph *g=&b->graphs[slot];g->rows=rows;g->cols=cols;
 snprintf(g->graph_name,sizeof(g->graph_name),"hepta_custom_scalar_fp32_dense_%u",slot);
 snprintf(g->node_name,sizeof(g->node_name),"dense_%u",slot);
 for(unsigned i=0;i<4;i++)snprintf(g->names[i],sizeof(g->names[i]),"dense_%u_tensor_%u",slot,i);
 /* This graph uses the separately registered DSP scalar FP32 implementation. */
 Qnn_ErrorHandle_t create_rc=b->api.graphCreate(b->context,g->graph_name,NULL,&g->graph);
 if(!qnn_ok(b,"graph_create",slot,create_rc))return LSQ_QNN_FAILURE;
 if(!g->graph)return record_failure(b,"graph_create_null",slot,LSQ_QNN_FAILURE,1,create_rc);
 unsigned size=4;
 g->weight=calloc(rows*cols,size);g->bias=calloc(rows,size);
 if(!g->weight||!g->bias)return LSQ_ARGUMENT;
 for(unsigned i=0;i<rows*cols;i++){
  if(!isfinite(w[i]))return LSQ_NONFINITE;
  if(size==4)((float *)g->weight)[i]=w[i];
  else {uint16_t h=lsq_float_to_half(w[i]);if(!isfinite(lsq_half_to_float(h)))return LSQ_NONFINITE;((uint16_t *)g->weight)[i]=h;}
 }
 for(unsigned i=0;i<rows;i++){
  if(!isfinite(bias[i]))return LSQ_NONFINITE;
  if(size==4)((float *)g->bias)[i]=bias[i];
  else {uint16_t h=lsq_float_to_half(bias[i]);if(!isfinite(lsq_half_to_float(h)))return LSQ_NONFINITE;((uint16_t *)g->bias)[i]=h;}
 }
 int rc=create_tensor(b,g,0,QNN_TENSOR_TYPE_APP_WRITE,2,1,cols,NULL,0,deadline);if(rc)return rc;
 rc=create_tensor(b,g,1,QNN_TENSOR_TYPE_STATIC,2,rows,cols,g->weight,rows*cols*size,deadline);if(rc)return rc;
 rc=create_tensor(b,g,2,QNN_TENSOR_TYPE_STATIC,1,rows,0,g->bias,rows*size,deadline);if(rc)return rc;
 rc=create_tensor(b,g,3,QNN_TENSOR_TYPE_APP_READ,2,1,rows,NULL,0,deadline);if(rc)return rc;
 Qnn_OpConfig_t op=QNN_OPCONFIG_INIT;op.v1.name=g->node_name;op.v1.packageName="hepta.Fp32Probe";
 op.v1.typeName="Dense316Fp32";
 Qnn_Tensor_t ordered_inputs[3]={g->tensor[1],g->tensor[0],g->tensor[2]};
 op.v1.numOfInputs=3;op.v1.inputTensors=ordered_inputs;
 op.v1.numOfOutputs=1;op.v1.outputTensors=&g->tensor[3];
 if(!scope(b,deadline))return record_failure(b,"validate_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 if(!qnn_ok(b,"backend_validate",slot,b->api.backendValidateOpConfig(b->backend,op)))return LSQ_QNN_FAILURE;
 if(!scope(b,deadline))return record_failure(b,"add_node_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 if(!qnn_ok(b,"graph_add_node",slot,b->api.graphAddNode(g->graph,op)))return LSQ_QNN_FAILURE;
 if(!scope(b,deadline))return record_failure(b,"finalize_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 Qnn_ErrorHandle_t qr=b->api.graphFinalize(g->graph,NULL,NULL);
 if(!qnn_ok(b,"graph_finalize",slot,qr))return LSQ_QNN_FAILURE;
 if(!scope(b,deadline))return record_failure(b,"finalize_return_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 b->graph_count++;return LSQ_OK;
}
static int build_affine_probe(LsqBank *b,uint64_t deadline) {
 const unsigned slot=11;LsqGraph *g=&b->graphs[slot];g->rows=32;g->cols=32;
 if(!scope(b,deadline))return record_failure(b,"affine_graph_scope",slot,LSQ_RETIRED_OR_DEADLINE,0,0);
 snprintf(g->graph_name,sizeof(g->graph_name),"hepta_custom_scalar_fp32_affine");
 snprintf(g->node_name,sizeof(g->node_name),"affine_fp32_gap");
 for(unsigned i=0;i<4;i++)snprintf(g->names[i],sizeof(g->names[i]),"affine_tensor_%u",i);
 Qnn_ErrorHandle_t q=b->api.graphCreate(b->context,g->graph_name,NULL,&g->graph);
 if(!qnn_ok(b,"affine_graph_create",slot,q))return LSQ_QNN_FAILURE;
 if(!g->graph)return record_failure(b,"affine_graph_create_null",slot,LSQ_QNN_FAILURE,1,q);
 g->weight=calloc(32,4);g->bias=calloc(32,4);if(!g->weight||!g->bias)return LSQ_ARGUMENT;
 for(unsigned i=0;i<32;i++){((float*)g->weight)[i]=i%4==2?1.0f-0x1p-23f:1.0f;((float*)g->bias)[i]=i%4==2?-1.0f:i%4==3?-0x1p-12f:0x1p-12f;}
 int rc=create_tensor(b,g,0,QNN_TENSOR_TYPE_APP_WRITE,2,1,32,NULL,0,deadline);if(rc)return rc;
 rc=create_tensor(b,g,1,QNN_TENSOR_TYPE_STATIC,2,1,32,g->weight,128,deadline);if(rc)return rc;
 rc=create_tensor(b,g,2,QNN_TENSOR_TYPE_STATIC,1,32,0,g->bias,128,deadline);if(rc)return rc;
 rc=create_tensor(b,g,3,QNN_TENSOR_TYPE_APP_READ,2,1,32,NULL,0,deadline);if(rc)return rc;
 Qnn_OpConfig_t op=QNN_OPCONFIG_INIT;op.v1.name=g->node_name;op.v1.packageName="hepta.Fp32Probe";
 op.v1.typeName="Affine32Fp32";op.v1.numOfInputs=3;op.v1.inputTensors=g->tensor;
 op.v1.numOfOutputs=1;op.v1.outputTensors=&g->tensor[3];
 if(!scope(b,deadline))return LSQ_RETIRED_OR_DEADLINE;
 if(!qnn_ok(b,"affine_backend_validate",slot,b->api.backendValidateOpConfig(b->backend,op)))return LSQ_QNN_FAILURE;
 if(!scope(b,deadline))return LSQ_RETIRED_OR_DEADLINE;
 if(!qnn_ok(b,"affine_graph_add_node",slot,b->api.graphAddNode(g->graph,op)))return LSQ_QNN_FAILURE;
 if(!scope(b,deadline))return LSQ_RETIRED_OR_DEADLINE;
 if(!qnn_ok(b,"affine_graph_finalize",slot,b->api.graphFinalize(g->graph,NULL,NULL)))return LSQ_QNN_FAILURE;
 return scope(b,deadline)?LSQ_OK:LSQ_RETIRED_OR_DEADLINE;
}
int lsq_bank_open(const QnnInterface_t *provider,Qnn_BackendHandle_t backend,Qnn_DeviceHandle_t device,
                  LsqControl *control,LsqPrecision precision,uint64_t deadline,LsqBank **out) {
 if(!out)return LSQ_ARGUMENT;*out=NULL;
 if(precision!=LSQ_HTP_CUSTOM_SCALAR_F32)return LSQ_UNSUPPORTED;
 LsqPrecisionContract contract;int policy=lsq_precision_contract(precision,&contract);
 if(policy)return policy;
 if(!contract.htp_math_contract_eligible)return LSQ_UNSUPPORTED;
 if(!owner(control))return LSQ_WRONG_THREAD;
 if(!provider||!backend||!device)return LSQ_ARGUMENT;
 Qnn_Version_t c=provider->apiVersion.coreApiVersion,v=provider->apiVersion.backendApiVersion;
 if(provider->backendId!=6||c.major!=2||c.minor!=27||c.patch!=0||v.major!=5||v.minor!=37||v.patch!=0||
    !provider->providerName||strcmp(provider->providerName,"HTP_QTI_AISW"))return LSQ_IDENTITY;
 if(!current_unlocked(control,deadline))return LSQ_RETIRED_OR_DEADLINE;
 const QNN_INTERFACE_VER_TYPE *api=&provider->QNN_INTERFACE_VER_NAME;
 const char *build=NULL;if(!api_complete(api)||api->backendGetBuildId(&build)!=QNN_SUCCESS||
  !build||strcmp(build,QNN_SDK_BUILD_ID))return LSQ_IDENTITY;
 if(!current_unlocked(control,deadline))return LSQ_RETIRED_OR_DEADLINE;
 LsqBank *b=calloc(1,sizeof(*b));if(!b)return LSQ_ARGUMENT;
 b->api=*api;b->backend=backend;b->device=device;b->control=control;b->precision=precision;
 pthread_mutex_lock(&control->publication);
 if(!current_unlocked(control,deadline)||control->live_banks||control->active_calls){
  pthread_mutex_unlock(&control->publication);free(b);return LSQ_RETIRED_OR_DEADLINE;}
 control->live_banks++;control->active_calls++;pthread_mutex_unlock(&control->publication);
 *out=b;
 int rc=LSQ_OK;
 Qnn_ErrorHandle_t context_rc=b->api.contextCreate(backend,device,NULL,&b->context);
 if(!qnn_ok(b,"context_create",UINT_MAX,context_rc))rc=LSQ_QNN_FAILURE;
 else if(!b->context)rc=record_failure(b,"context_create_null",UINT_MAX,LSQ_QNN_FAILURE,1,context_rc);
 for(unsigned i=0;rc==LSQ_OK&&i<11;i++)rc=build_graph(b,i,deadline);
 if(rc==LSQ_OK)rc=build_affine_probe(b,deadline);
 if(rc!=LSQ_OK)lsq_control_retire(control);
 end_call(b);
 /* Even failure returns the owned partial bank. Caller must close; buffers stay until contextFree. */
 return rc;
}
typedef struct {uint64_t ids[512];unsigned count;LsqDenseReceipt *receipt;} LsqProfileWalk;
static int visit_profile(LsqBank *b,LsqProfileWalk *p,QnnProfile_EventId_t id,unsigned depth) {
 if(depth>8||p->count>=512)return 0;
 for(unsigned i=0;i<p->count;i++)if(p->ids[i]==(uint64_t)id)return 0;
 p->ids[p->count++]=(uint64_t)id;
 QnnProfile_EventData_t d=QNN_PROFILE_EVENT_DATA_INIT;
 Qnn_ErrorHandle_t rc=b->api.profileGetEventData(id,&d);
 if(rc!=QNN_SUCCESS){p->receipt->profile_rc=rc;record_failure(b,"profile_event_data",p->receipt->slot,LSQ_PROFILE_REJECTED,1,rc);return 0;}
 if(d.type==QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC&&
    d.unit==QNN_PROFILE_EVENTUNIT_MICROSEC&&d.value>0){
  unsigned n=p->receipt->positive_3004_count;if(n>=128)return 0;
  p->receipt->positive_3004_us[n]=d.value;p->receipt->positive_3004_count++;
 }
 const QnnProfile_EventId_t *children=NULL;uint32_t n=0;
 rc=b->api.profileGetSubEvents(id,&children,&n);
 if(rc!=QNN_SUCCESS){p->receipt->profile_rc=rc;record_failure(b,"profile_subevents",p->receipt->slot,LSQ_PROFILE_REJECTED,1,rc);return 0;}
 if(n>512-p->count||(n&&!children))return 0;
 for(unsigned i=0;i<n;i++)if(!visit_profile(b,p,children[i],depth+1))return 0;
 return 1;
}
static int read_profile(LsqBank *b,LsqDenseReceipt *r) {
 const QnnProfile_EventId_t *events=NULL;uint32_t n=0;
 Qnn_ErrorHandle_t rc=b->api.profileGetEvents(b->profile,&events,&n);r->profile_rc=rc;
 if(rc!=QNN_SUCCESS){record_failure(b,"profile_events",r->slot,LSQ_PROFILE_REJECTED,1,rc);return 0;}
 if(n>512||(n&&!events))return 0;
 LsqProfileWalk walk;memset(&walk,0,sizeof(walk));walk.receipt=r;
 int complete=1;for(unsigned i=0;i<n;i++)if(!visit_profile(b,&walk,events[i],0)){complete=0;break;}
 r->profile_events=walk.count;r->profile_complete=complete;
 return complete&&r->positive_3004_count>0;
}
static int bank_dense(void *opaque,unsigned slot,const double *input,unsigned n,double *output,
                       unsigned rows,uint64_t deadline) {
 LsqBank *b=opaque;
 if(!b||slot>=12||!input||!output||b->graph_count!=11||n!=b->graphs[slot].cols||rows!=b->graphs[slot].rows)
  return LSQ_ARGUMENT;
 if(!owner(b->control))return LSQ_WRONG_THREAD;
 for(unsigned i=0;i<n;i++)if(!isfinite(input[i])||!isfinite((float)input[i]))return LSQ_NONFINITE;
 if(b->receipt_sequence==UINT64_MAX)return LSQ_STATE_REJECTED;
 int rc=begin_call(b,deadline);if(rc)return rc;
 LsqDenseReceipt r;memset(&r,0,sizeof(r));r.slot=slot;r.requested_profile=b->precision;
 r.tensor_bits=32;r.math_bits=32;
 r.math_contract_documented=1;r.hardware_precision_observed=0;
 r.graph_nodes=1;r.graph_tensors=4;r.execute_rc=UINT64_MAX;r.profile_rc=UINT64_MAX;
 r.started_ns=LSQ_CLOCK_NS();
 union {float f[71];uint16_t h[71];} in;
 union {float f[64];uint16_t h[64];} out;
 memset(&in,0,sizeof(in));memset(&out,0,sizeof(out));
 unsigned size=4;
 /* Positive timing and RC0 cannot certify an unwritten output element. */
 int output_guard=lsq_output_sentinel(&out,rows,size*8);
 if(output_guard!=LSQ_OK)rc=output_guard;
 for(unsigned i=0;i<n;i++){
  if(size==4)in.f[i]=(float)input[i];
  else {in.h[i]=lsq_float_to_half((float)input[i]);if(!isfinite(lsq_half_to_float(in.h[i])))rc=LSQ_NONFINITE;}
 }
 if(rc==LSQ_OK&&scope(b,deadline)&&!b->profile){
  Qnn_ErrorHandle_t qr=b->api.profileCreate(b->backend,QNN_PROFILE_LEVEL_BASIC,&b->profile);
  if(!qnn_ok(b,"profile_create",slot,qr)||!b->profile){
   r.profile_rc=qr;rc=LSQ_QNN_FAILURE;
   if(!b->profile)record_failure(b,"profile_create_null",slot,rc,1,qr);
  }
 }else if(rc==LSQ_OK)rc=LSQ_RETIRED_OR_DEADLINE;
 if(rc==LSQ_OK&&scope(b,deadline)){
  Qnn_Tensor_t ti=b->graphs[slot].tensor[0],to=b->graphs[slot].tensor[3];
  ti.v1.clientBuf.data=&in;ti.v1.clientBuf.dataSize=n*size;
  to.v1.clientBuf.data=&out;to.v1.clientBuf.dataSize=rows*size;
  r.execute_rc=b->api.graphExecute(b->graphs[slot].graph,&ti,1,&to,1,b->profile,NULL);
  r.returned_ns=LSQ_CLOCK_NS();
  if(!qnn_ok(b,"graph_execute",slot,r.execute_rc))rc=LSQ_QNN_FAILURE;
  int profiled=read_profile(b,&r);
  if(!profiled&&rc==LSQ_OK)rc=record_failure(b,"hardware_profile_rejected",slot,LSQ_PROFILE_REJECTED,0,0);
  r.hardware_execute_observed=r.execute_rc==QNN_SUCCESS&&profiled;
 }else if(rc==LSQ_OK)rc=LSQ_RETIRED_OR_DEADLINE;
 if(b->profile){
  Qnn_ErrorHandle_t qr=b->api.profileFree(b->profile);
  if(cleanup_ok(b,"profile_free",qr))b->profile=NULL;
  else {r.profile_rc=qr;rc=LSQ_CLEANUP_PENDING;}
 }
 double proposed[64];r.output_elements=rows;
 output_guard=lsq_output_finite(&out,rows,size*8,proposed,&r.finite_output_elements);
 if(output_guard!=LSQ_OK&&rc==LSQ_OK)rc=record_failure(b,"dense_output_nonfinite",slot,output_guard,0,0);
 r.output_payload_finite=r.finite_output_elements==rows;
 pthread_mutex_lock(&b->control->publication);
 r.admission_ns=LSQ_CLOCK_NS();
 if((b->closed||!current_at(b->control,deadline,r.admission_ns))&&rc==LSQ_OK)rc=LSQ_RETIRED_OR_DEADLINE;
 if(rc==LSQ_OK){memcpy(output,proposed,rows*sizeof(double));r.output_accepted=1;}
 else {record_failure(b,"dense_return_rejected",slot,rc,0,0);atomic_store_explicit(&b->control->retired,1,memory_order_release);r.output_discarded=1;}
 r.finished_ns=LSQ_CLOCK_NS();r.retired=atomic_load(&b->control->retired);
 r.deadline_expired=!r.finished_ns||r.finished_ns>=deadline;
 b->last=r;b->receipt_sequence++;b->control->active_calls--;pthread_mutex_unlock(&b->control->publication);
 return rc;
}
int lsq_bank_affine_check(LsqBank *b,uint64_t deadline,double actual[32]) {
 if(!actual)return LSQ_ARGUMENT;
 double x[32],expected[32];for(unsigned i=0;i<32;i++){
  x[i]=i%4==2?1.0+0x1p-23:i%4==3?-1.0:1.0+(i%4==1?0x1p-12:0.0);
  expected[i]=i%4==2?0.0:i%4==3?-1.0-0x1p-12:x[i]+0x1p-12;actual[i]=NAN;
 }
 int rc=bank_dense(b,11,x,32,actual,32,deadline);if(rc)return rc;
 for(unsigned i=0;i<32;i++)if(actual[i]!=expected[i]){
  lsq_control_retire(b->control);return record_failure(b,"affine_fp32_gap_failed",11,LSQ_PROFILE_REJECTED,0,0);
 }
 return LSQ_OK;
}
static int bank_current(void *opaque,uint64_t deadline){return scope((LsqBank *)opaque,deadline);}
LsqKernel lsq_bank_kernel(LsqBank *b) {
 LsqKernel k;memset(&k,0,sizeof(k));
 if(!b||!owner(b->control)||b->closed||b->graph_count!=11)return k;
 k.opaque=b;k.runtime_core=b->control->runtime_core;k.precision=b->precision;k.current=bank_current;k.dense=bank_dense;return k;
}
int lsq_bank_close(LsqBank *b) {
 if(!b||!owner(b->control))return LSQ_WRONG_THREAD;
 if(b->closed)return b->cleanup_known?LSQ_OK:LSQ_CLEANUP_PENDING;
 lsq_control_retire(b->control);
 pthread_mutex_lock(&b->control->publication);
 if(b->control->active_calls){pthread_mutex_unlock(&b->control->publication);return LSQ_CLEANUP_PENDING;}
 pthread_mutex_unlock(&b->control->publication);
 if(b->profile){
  if(!cleanup_ok(b,"profile_free",b->api.profileFree(b->profile)))return LSQ_CLEANUP_PENDING;
  b->profile=NULL;
 }
 if(b->context){
  if(!cleanup_ok(b,"context_free",b->api.contextFree(b->context,NULL)))return LSQ_CLEANUP_PENDING;
  b->context=NULL;
 }
 for(unsigned i=0;i<12;i++){
  free(b->graphs[i].weight);free(b->graphs[i].bias);
  b->graphs[i].weight=NULL;b->graphs[i].bias=NULL;b->graphs[i].graph=NULL;
 }
 b->closed=1;b->cleanup_known=1;
 pthread_mutex_lock(&b->control->publication);b->control->live_banks--;pthread_mutex_unlock(&b->control->publication);
 return LSQ_OK;
}
int lsq_bank_cleanup_known(const LsqBank *b){return b&&b->closed&&b->cleanup_known&&!b->context&&!b->profile;}
int lsq_bank_destroy(LsqBank *b) {
 if(!b||!owner(b->control))return LSQ_WRONG_THREAD;
 if(!lsq_bank_cleanup_known(b))return LSQ_CLEANUP_PENDING;
 free(b);return LSQ_OK;
}
const LsqDenseReceipt *lsq_bank_last_receipt(const LsqBank *b){return b&&owner(b->control)?&b->last:NULL;}
uint64_t lsq_bank_receipt_sequence(const LsqBank *b){return b&&owner(b->control)?b->receipt_sequence:0;}
unsigned lsq_bank_graph_count(const LsqBank *b){return b?b->graph_count:0;}

int lsq_bank_failure(const LsqBank *b,LsqFailure *out) {
 if(!b||!out)return LSQ_ARGUMENT;if(!owner(b->control))return LSQ_WRONG_THREAD;
 *out=b->failure;return LSQ_OK;
}
