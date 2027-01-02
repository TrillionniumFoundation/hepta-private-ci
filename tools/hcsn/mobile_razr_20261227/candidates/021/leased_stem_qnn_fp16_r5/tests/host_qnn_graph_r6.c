/* HOST-only QNN function-table fixture. No Qualcomm runtime is loaded. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include <pthread.h>
#include <sched.h>
static uint64_t test_clock=1000000000,expire_clock_value;
static unsigned expire_after_reads;
static uint64_t clock_fixture(void){
 uint64_t sampled=test_clock;
 if(expire_after_reads&&--expire_after_reads==0)test_clock=expire_clock_value;
 return sampled;
}
#define LSQ_CLOCK_NS clock_fixture
#include "lsq_qnn_bank.c"
static atomic_uint checks;
#define CHECK(x) do{if(!(x)){fprintf(stderr,"CHECK failed at %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);}checks++;}while(0)
typedef struct {unsigned slot,count;Qnn_Tensor_t t[4];int live;} MockGraph;
typedef struct {
 MockGraph graphs[11];unsigned graphs_created,finalized,validated,nodes,tensors,executes,profiles_created,profiles_freed,contexts_freed;
 unsigned precision_requests[2];LsqPrecision selected;int fault,context_live,profile_live;
 unsigned fail_slot;LsqControl *control;LsqBank *bank;
} Mock;
static Mock mock;
static const char *ID="5555555555555555555555555555555555555555555555555555555555555555";
enum {F_NONE,F_GRAPH,F_TENSOR,F_VALIDATE,F_ADD,F_FINALIZE,F_EXECUTE,F_NO_PROFILE,F_PROFILE_READ,
 F_BAD_UNIT,F_CYCLE,F_PROFILE_FREE,F_CONTEXT_FREE,F_RETIRE_IN_EXEC,F_EXPIRE_IN_EXEC,F_CLOSE_IN_EXEC,F_EXPIRE_AFTER_ADMISSION,F_NO_OUTPUT,F_MISSING_LAST_OUTPUT};
static Qnn_ErrorHandle_t build_id(const char **out){*out=QNN_SDK_BUILD_ID;return QNN_SUCCESS;}
static Qnn_ErrorHandle_t create_context(Qnn_BackendHandle_t backend,Qnn_DeviceHandle_t device,
 const QnnContext_Config_t **cfg,Qnn_ContextHandle_t *out){
 CHECK(backend==(void *)1&&device==(void *)2&&cfg==NULL&&!mock.context_live);mock.context_live=1;*out=&mock;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t free_context(Qnn_ContextHandle_t c,Qnn_ProfileHandle_t p){
 CHECK(c==&mock&&mock.context_live&&p==NULL&&mock.control->active_calls==0);
 if(mock.fault==F_CONTEXT_FREE)return 1;
 CHECK(!mock.profile_live);mock.context_live=0;mock.contexts_freed++;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t create_graph(Qnn_ContextHandle_t c,const char *name,const QnnGraph_Config_t **cfg,Qnn_GraphHandle_t *out){
 CHECK(c==&mock&&name&&cfg==NULL);
 /* The deprecated graph-precision option must be absent. */
 mock.precision_requests[mock.selected==LSQ_HTP_F32_IO_F16_MATH?0:1]++;
 if(mock.fault==F_GRAPH&&mock.graphs_created==mock.fail_slot)return 1;
 CHECK(mock.graphs_created<11);
 MockGraph *g=&mock.graphs[mock.graphs_created];memset(g,0,sizeof(*g));g->slot=mock.graphs_created++;g->live=1;*out=g;return QNN_SUCCESS;
}
static int values_match(const void *raw,const float *ref,unsigned n,int half_type){
 for(unsigned i=0;i<n;i++){
  if(half_type){if(((const uint16_t *)raw)[i]!=lsq_float_to_half(ref[i]))return 0;}
  else if(lsq_float_bits(((const float *)raw)[i])!=lsq_float_bits(ref[i]))return 0;
 }return 1;
}
static Qnn_ErrorHandle_t mock_tensor_create(Qnn_GraphHandle_t handle,Qnn_Tensor_t *t){
 MockGraph *g=handle;CHECK(g&&g->live&&g->count<4);
 if(mock.fault==F_TENSOR&&g->slot==mock.fail_slot)return 1;
 CHECK(t&&t->version==QNN_TENSOR_VERSION_1&&t->v1.id==0&&t->v1.name);
 unsigned i=g->count;const float *w,*b;unsigned rows,cols;CHECK(lsq_parameter(g->slot,&w,&b,&rows,&cols)==0);
 int half_type=t->v1.dataType==QNN_DATATYPE_FLOAT_16;
 CHECK(half_type||t->v1.dataType==QNN_DATATYPE_FLOAT_32);unsigned size=half_type?2:4;
 if(i==0){CHECK(t->v1.type==QNN_TENSOR_TYPE_APP_WRITE&&t->v1.rank==2&&t->v1.dimensions[0]==1&&t->v1.dimensions[1]==cols);CHECK(!t->v1.clientBuf.data&&t->v1.clientBuf.dataSize==0);}
 if(i==1){CHECK(t->v1.type==QNN_TENSOR_TYPE_STATIC&&t->v1.rank==2&&t->v1.dimensions[0]==rows&&t->v1.dimensions[1]==cols);CHECK(t->v1.clientBuf.dataSize==rows*cols*size&&values_match(t->v1.clientBuf.data,w,rows*cols,half_type));}
 if(i==2){CHECK(t->v1.type==QNN_TENSOR_TYPE_STATIC&&t->v1.rank==1&&t->v1.dimensions[0]==rows);CHECK(t->v1.clientBuf.dataSize==rows*size&&values_match(t->v1.clientBuf.data,b,rows,half_type));}
 if(i==3){CHECK(t->v1.type==QNN_TENSOR_TYPE_APP_READ&&t->v1.rank==2&&t->v1.dimensions[0]==1&&t->v1.dimensions[1]==rows);CHECK(!t->v1.clientBuf.data&&t->v1.clientBuf.dataSize==0);}
 t->v1.id=1000+g->slot*4+i;g->t[i]=*t;g->count++;mock.tensors++;return QNN_SUCCESS;
}
static int op_ok(Qnn_OpConfig_t op){
 if(op.version!=QNN_OPCONFIG_VERSION_1||!op.v1.name||strcmp(op.v1.packageName,"qti.aisw")||
 strcmp(op.v1.typeName,"FullyConnected")||op.v1.numOfInputs!=3||op.v1.numOfOutputs!=1||op.v1.numOfParams!=0)return 0;
 unsigned slot=(op.v1.inputTensors[0].v1.id-1000)/4;if(slot>=11)return 0;
 for(unsigned i=0;i<3;i++)if(op.v1.inputTensors[i].v1.id!=1000+slot*4+i)return 0;
 return op.v1.outputTensors[0].v1.id==1000+slot*4+3;
}
static Qnn_ErrorHandle_t validate_op(Qnn_BackendHandle_t b,Qnn_OpConfig_t op){
 CHECK(b==(void *)1&&op_ok(op));unsigned slot=(op.v1.inputTensors[0].v1.id-1000)/4;
 if(mock.fault==F_VALIDATE&&slot==mock.fail_slot)return 1;mock.validated++;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t add_node(Qnn_GraphHandle_t h,Qnn_OpConfig_t op){
 MockGraph *g=h;CHECK(g&&g->count==4&&op_ok(op));
 if(mock.fault==F_ADD&&g->slot==mock.fail_slot)return 1;mock.nodes++;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t finalize(Qnn_GraphHandle_t h,Qnn_ProfileHandle_t p,Qnn_SignalHandle_t s){
 MockGraph *g=h;CHECK(g&&g->count==4&&p==NULL&&s==NULL);
 if(mock.fault==F_FINALIZE&&g->slot==mock.fail_slot)return 1;mock.finalized++;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t profile_create(Qnn_BackendHandle_t b,QnnProfile_Level_t level,Qnn_ProfileHandle_t *p){
 CHECK(b==(void *)1&&level==QNN_PROFILE_LEVEL_DETAILED&&!mock.profile_live);
 mock.profile_live=1;mock.profiles_created++;*p=(void *)3;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t profile_free(Qnn_ProfileHandle_t p){
 CHECK(p==(void *)3&&mock.profile_live);if(mock.fault==F_PROFILE_FREE)return 1;
 mock.profile_live=0;mock.profiles_freed++;return QNN_SUCCESS;
}
static void *retire_thread(void *c){lsq_control_retire(c);return NULL;}
static Qnn_ErrorHandle_t execute(Qnn_GraphHandle_t h,const Qnn_Tensor_t *in,uint32_t ni,Qnn_Tensor_t *out,uint32_t no,Qnn_ProfileHandle_t p,Qnn_SignalHandle_t signal){
 MockGraph *g=h;CHECK(g&&g->live&&ni==1&&no==1&&p==(void *)3&&signal==NULL&&mock.control->active_calls==1);
 CHECK(in[0].v1.id==g->t[0].v1.id&&out[0].v1.id==g->t[3].v1.id);
 CHECK(!g->t[0].v1.clientBuf.data&&!g->t[3].v1.clientBuf.data);
 unsigned rows=g->t[1].v1.dimensions[0],cols=g->t[1].v1.dimensions[1];
 int half_type=in->v1.dataType==QNN_DATATYPE_FLOAT_16;unsigned size=half_type?2:4;
 CHECK(in->v1.clientBuf.dataSize==cols*size&&out->v1.clientBuf.dataSize==rows*size);
 const void *weights=g->t[1].v1.clientBuf.data,*bias=g->t[2].v1.clientBuf.data;
 for(unsigned r=0;r<rows;r++){
  float sum=0;for(unsigned c=0;c<cols;c++){
   float w=half_type?lsq_half_to_float(((const uint16_t *)weights)[r*cols+c]):((const float *)weights)[r*cols+c];
   float x=half_type?lsq_half_to_float(((const uint16_t *)in->v1.clientBuf.data)[c]):((const float *)in->v1.clientBuf.data)[c];
   float product=w*x;sum=sum+product;
  }
  float b=half_type?lsq_half_to_float(((const uint16_t *)bias)[r]):((const float *)bias)[r];
  if(mock.fault==F_NO_OUTPUT||(mock.fault==F_MISSING_LAST_OUTPUT&&r+1==rows))continue;
  if(half_type)((uint16_t *)out->v1.clientBuf.data)[r]=lsq_float_to_half(sum+b);
  else ((float *)out->v1.clientBuf.data)[r]=sum+b;
 }
 mock.executes++;
 if(mock.fault==F_RETIRE_IN_EXEC){pthread_t t;CHECK(pthread_create(&t,NULL,retire_thread,mock.control)==0);CHECK(pthread_join(t,NULL)==0);}
 if(mock.fault==F_EXPIRE_IN_EXEC)test_clock=mock.control->task_deadline_ns;
 if(mock.fault==F_CLOSE_IN_EXEC)CHECK(lsq_bank_close(mock.bank)==LSQ_CLEANUP_PENDING);
 if(mock.fault==F_EXPIRE_AFTER_ADMISSION){expire_after_reads=2;expire_clock_value=mock.control->task_deadline_ns;}
 test_clock+=10;return mock.fault==F_EXECUTE?1:QNN_SUCCESS;
}
static Qnn_ErrorHandle_t events(Qnn_ProfileHandle_t p,const QnnProfile_EventId_t **ids,uint32_t *n){
 static const QnnProfile_EventId_t event=7;CHECK(p==(void *)3);
 *ids=&event;*n=mock.fault==F_NO_PROFILE?0:1;return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t event_data(QnnProfile_EventId_t id,QnnProfile_EventData_t *d){
 CHECK(id==7);if(mock.fault==F_PROFILE_READ)return 1;
 *d=(QnnProfile_EventData_t)QNN_PROFILE_EVENT_DATA_INIT;d->type=QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC;
 d->unit=mock.fault==F_BAD_UNIT?QNN_PROFILE_EVENTUNIT_CYCLES:QNN_PROFILE_EVENTUNIT_MICROSEC;d->value=123;
 d->identifier="HOST-SYNTHETIC-PROFILE-NOT-DEVICE";return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t subevents(QnnProfile_EventId_t id,const QnnProfile_EventId_t **ids,uint32_t *n){
 static const QnnProfile_EventId_t event=7;CHECK(id==7);*ids=&event;*n=mock.fault==F_CYCLE?1:0;return QNN_SUCCESS;
}
static QnnInterface_t provider(void) {
 QnnInterface_t p;memset(&p,0,sizeof(p));p.backendId=6;p.providerName="HTP_QTI_AISW";
 p.apiVersion.coreApiVersion=(Qnn_Version_t){2,27,0};p.apiVersion.backendApiVersion=(Qnn_Version_t){5,37,0};
 QNN_INTERFACE_VER_TYPE *a=&p.QNN_INTERFACE_VER_NAME;
 a->backendGetBuildId=build_id;a->contextCreate=create_context;a->contextFree=free_context;
 a->graphCreate=create_graph;a->tensorCreateGraphTensor=mock_tensor_create;a->backendValidateOpConfig=validate_op;
 a->graphAddNode=add_node;a->graphFinalize=finalize;a->graphExecute=execute;
 a->profileCreate=profile_create;a->profileFree=profile_free;a->profileGetEvents=events;
 a->profileGetEventData=event_data;a->profileGetSubEvents=subevents;return p;
}
static LsqControl control;
static LsqBank *fresh(LsqPrecision precision,int fault,int expected) {
 memset(&mock,0,sizeof(mock));test_clock=1000000000;expire_after_reads=0;mock.fault=fault;mock.fail_slot=2;mock.selected=precision;
 CHECK(lsq_control_init(&control,ID,test_clock+1000000000)==LSQ_OK);mock.control=&control;
 QnnInterface_t p=provider();LsqBank *b=NULL;
 int rc=lsq_bank_open(&p,(void *)1,(void *)2,&control,precision,control.task_deadline_ns,&b);
 CHECK(rc==expected);mock.bank=b;return b;
}
static void cleanup(LsqBank *b) {
 CHECK(lsq_bank_close(b)==LSQ_OK);CHECK(lsq_bank_cleanup_known(b));
 CHECK(mock.contexts_freed==1&&!mock.context_live&&!mock.profile_live);
 CHECK(lsq_bank_close(b)==LSQ_OK&&mock.contexts_freed==1);
 CHECK(lsq_bank_destroy(b)==LSQ_OK);CHECK(lsq_control_destroy(&control)==LSQ_OK);
}
static void positive(LsqPrecision precision) {
 LsqBank *b=fresh(precision,F_NONE,LSQ_OK);CHECK(b&&lsq_bank_graph_count(b)==11);
 CHECK(mock.finalized==11&&mock.validated==11&&mock.nodes==11&&mock.tensors==44);
 CHECK(mock.precision_requests[precision==LSQ_HTP_F32_IO_F16_MATH?0:1]==11&&mock.precision_requests[precision==LSQ_HTP_F32_IO_F16_MATH?1:0]==0);
 LsqKernel k=lsq_bank_kernel(b);CHECK(k.opaque==b&&k.precision==precision&&!strcmp(k.runtime_core,ID));
 for(unsigned slot=0;slot<11;slot++){
  const float *w,*bias;unsigned rows,cols;CHECK(lsq_parameter(slot,&w,&bias,&rows,&cols)==LSQ_OK);
  double x[71]={0},before[71],y[64];unsigned col=cols-1;x[col]=1;memcpy(before,x,sizeof(x));
  CHECK(k.dense(k.opaque,slot,x,cols,y,rows,control.task_deadline_ns)==LSQ_OK);
  CHECK(!memcmp(x,before,sizeof(x)));
  for(unsigned r=0;r<rows;r++){
   float a=w[r*cols+col],z=bias[r];
   if(precision==LSQ_HTP_F16_IO_F16_MATH){a=lsq_half_to_float(lsq_float_to_half(a));z=lsq_half_to_float(lsq_float_to_half(z));}
   float expected=a+z;if(precision==LSQ_HTP_F16_IO_F16_MATH)expected=lsq_half_to_float(lsq_float_to_half(expected));
   CHECK(y[r]==(double)expected);
  }
  const LsqDenseReceipt *receipt=lsq_bank_last_receipt(b);
  CHECK(receipt&&receipt->output_accepted&&!receipt->output_discarded&&receipt->execute_rc==0&&receipt->profile_complete);
  CHECK(receipt->positive_3004_count==1&&receipt->positive_3004_us[0]==123&&receipt->hardware_execute_observed);
  CHECK(receipt->started_ns<=receipt->returned_ns&&receipt->returned_ns<=receipt->admission_ns&&receipt->admission_ns<=receipt->finished_ns&&!receipt->deadline_expired);
  CHECK(receipt->admission_ns<control.task_deadline_ns);
  CHECK(receipt->requested_profile==(unsigned)precision&&receipt->tensor_bits==(precision==LSQ_HTP_F32_IO_F16_MATH?32u:16u));
  CHECK(receipt->math_bits==16&&receipt->math_contract_documented&&!receipt->hardware_precision_observed);
  CHECK(receipt->output_payload_finite&&receipt->finite_output_elements==rows);
  LsqFailure f;CHECK(lsq_bank_failure(b,&f)==LSQ_OK&&!f.recorded);
 }
 CHECK(mock.executes==11&&mock.profiles_created==11&&mock.profiles_freed==11);
 CHECK(lsq_control_destroy(&control)==LSQ_CLEANUP_PENDING);
 CHECK(lsq_bank_destroy(b)==LSQ_CLEANUP_PENDING);cleanup(b);
}
static void construction_failures(void) {
 int faults[]={F_GRAPH,F_TENSOR,F_VALIDATE,F_ADD,F_FINALIZE};
 const char *stages[]={"graph_create","tensor_create","backend_validate","graph_add_node","graph_finalize"};
 for(unsigned i=0;i<sizeof(faults)/sizeof(faults[0]);i++){
  LsqBank *b=fresh(LSQ_HTP_F32_IO_F16_MATH,faults[i],LSQ_QNN_FAILURE);
  CHECK(b&&!lsq_bank_cleanup_known(b)&&atomic_load(&control.retired));
  CHECK(mock.precision_requests[1]==0&&mock.executes==0);
  LsqFailure f;CHECK(lsq_bank_failure(b,&f)==LSQ_OK&&f.recorded&&f.code==LSQ_QNN_FAILURE);
  CHECK(f.slot==2&&f.requested_profile==LSQ_HTP_F32_IO_F16_MATH&&f.qnn_rc_present&&f.qnn_rc==1&&!strcmp(f.stage,stages[i]));
  if(i==0){
   mock.fault=F_CONTEXT_FREE;CHECK(lsq_bank_close(b)==LSQ_CLEANUP_PENDING);
   CHECK(lsq_bank_failure(b,&f)==LSQ_OK&&!strcmp(f.stage,stages[i])&&f.qnn_rc==1);
   CHECK(f.cleanup_failure_recorded&&f.cleanup_qnn_rc==1&&!strcmp(f.cleanup_stage,"context_free"));
  }
  CHECK(lsq_bank_kernel(b).dense==NULL);mock.fault=F_NONE;cleanup(b);
 }
 memset(&mock,0,sizeof(mock));test_clock=1000000000;
 CHECK(lsq_control_init(&control,ID,test_clock+100000)==LSQ_OK);mock.control=&control;
 for(unsigned kind=0;kind<5;kind++){
  QnnInterface_t p=provider();if(kind==0)p.backendId=7;if(kind==1)p.apiVersion.backendApiVersion.minor=38;
  if(kind==2)p.providerName="OTHER";if(kind==3)p.QNN_INTERFACE_VER_NAME.profileGetEvents=NULL;
  if(kind==4)p.apiVersion.coreApiVersion.patch=1;
  LsqBank *b=(LsqBank *)1;
  CHECK(lsq_bank_open(&p,(void *)1,(void *)2,&control,LSQ_HTP_F32_IO_F16_MATH,control.task_deadline_ns,&b)==LSQ_IDENTITY&&b==NULL);
 }
 QnnInterface_t p=provider();LsqBank *b=NULL;
 LsqPrecision rejected[]={LSQ_F32_MATH_REQUIRED,LSQ_LEGACY_F16_REQUEST,LSQ_HOST_F32_REFERENCE};
 for(unsigned i=0;i<3;i++)CHECK(lsq_bank_open(&p,(void *)1,(void *)2,&control,rejected[i],control.task_deadline_ns,&b)==LSQ_UNSUPPORTED&&b==NULL);
 CHECK(lsq_bank_open(&p,(void *)1,(void *)2,&control,(LsqPrecision)0,control.task_deadline_ns,&b)==LSQ_ARGUMENT);
 CHECK(lsq_bank_open(&p,(void *)1,(void *)2,&control,LSQ_HTP_F16_IO_F16_MATH,control.task_deadline_ns+1,&b)==LSQ_RETIRED_OR_DEADLINE);
 CHECK(!mock.context_live&&mock.graphs_created==0);CHECK(lsq_control_destroy(&control)==LSQ_OK);
}
static void execution_failures(void) {
 int faults[]={F_EXECUTE,F_NO_PROFILE,F_PROFILE_READ,F_BAD_UNIT,F_CYCLE,F_PROFILE_FREE,F_RETIRE_IN_EXEC,F_EXPIRE_IN_EXEC,F_CLOSE_IN_EXEC};
 for(unsigned i=0;i<sizeof(faults)/sizeof(faults[0]);i++){
  LsqBank *b=fresh(LSQ_HTP_F32_IO_F16_MATH,F_NONE,LSQ_OK);LsqKernel k=lsq_bank_kernel(b);
  mock.fault=faults[i];double x[32]={0},y[64];for(unsigned j=0;j<64;j++)y[j]=999;
  int rc=k.dense(b,0,x,32,y,64,control.task_deadline_ns);
  CHECK(rc!=LSQ_OK&&mock.executes==1&&control.active_calls==0&&atomic_load(&control.retired));
  for(unsigned j=0;j<64;j++)CHECK(y[j]==999);
  CHECK(lsq_bank_last_receipt(b)->output_discarded&&!lsq_bank_last_receipt(b)->output_accepted);
  CHECK(k.dense(b,0,x,32,y,64,control.task_deadline_ns)!=LSQ_OK&&mock.executes==1);
  CHECK(!lsq_bank_cleanup_known(b)&&mock.context_live&&mock.contexts_freed==0);
  LsqFailure f;CHECK(lsq_bank_failure(b,&f)==LSQ_OK&&f.recorded&&f.requested_profile==LSQ_HTP_F32_IO_F16_MATH);
  if(faults[i]==F_EXECUTE)CHECK(!strcmp(f.stage,"graph_execute")&&f.qnn_rc_present&&f.qnn_rc==1);
  if(faults[i]==F_PROFILE_READ)CHECK(!strcmp(f.stage,"profile_event_data")&&f.qnn_rc_present&&f.qnn_rc==1);
  if(faults[i]==F_NO_PROFILE||faults[i]==F_BAD_UNIT||faults[i]==F_CYCLE)
   CHECK(!strcmp(f.stage,"hardware_profile_rejected")&&!f.qnn_rc_present&&f.code==LSQ_PROFILE_REJECTED);
  if(faults[i]==F_PROFILE_FREE)CHECK(f.cleanup_failure_recorded&&f.cleanup_qnn_rc==1&&!strcmp(f.cleanup_stage,"profile_free"));
  if(faults[i]==F_RETIRE_IN_EXEC||faults[i]==F_EXPIRE_IN_EXEC||faults[i]==F_CLOSE_IN_EXEC)
   CHECK(!f.qnn_rc_present&&f.code==LSQ_RETIRED_OR_DEADLINE);
  mock.fault=F_NONE;cleanup(b);
 }
 LsqBank *b=fresh(LSQ_HTP_F32_IO_F16_MATH,F_NONE,LSQ_OK);
 mock.fault=F_CONTEXT_FREE;CHECK(lsq_bank_close(b)==LSQ_CLEANUP_PENDING);
 CHECK(!lsq_bank_cleanup_known(b)&&mock.context_live&&control.live_banks==1&&mock.contexts_freed==0);
 CHECK(lsq_control_destroy(&control)==LSQ_CLEANUP_PENDING&&lsq_bank_destroy(b)==LSQ_CLEANUP_PENDING);
 mock.fault=F_NONE;cleanup(b);
}
static void *wrong_thread(void *arg) {
 LsqBank *b=arg;LsqKernel k=lsq_bank_kernel(b);CHECK(k.dense==NULL);
 double x[32]={0},y[64];CHECK(bank_dense(b,0,x,32,y,64,control.task_deadline_ns)==LSQ_WRONG_THREAD);
 CHECK(lsq_bank_close(b)==LSQ_WRONG_THREAD);CHECK(lsq_control_destroy(&control)==LSQ_WRONG_THREAD);return NULL;
}
static void ownership(void) {
 LsqBank *b=fresh(LSQ_HTP_F16_IO_F16_MATH,F_NONE,LSQ_OK);
 pthread_t t;CHECK(pthread_create(&t,NULL,wrong_thread,b)==0);CHECK(pthread_join(t,NULL)==0);
 CHECK(mock.executes==0&&mock.context_live&&control.active_calls==0);
 LsqKernel k=lsq_bank_kernel(b);double x[32]={0},y[64];
 CHECK(k.dense(b,0,x,31,y,64,control.task_deadline_ns)==LSQ_ARGUMENT&&mock.executes==0);
 x[0]=INFINITY;CHECK(k.dense(b,0,x,32,y,64,control.task_deadline_ns)==LSQ_NONFINITE&&mock.executes==0);
 x[0]=1e100;CHECK(k.dense(b,0,x,32,y,64,control.task_deadline_ns)==LSQ_NONFINITE&&mock.executes==0);
 lsq_control_retire(&control);CHECK(k.dense(b,0,x,32,y,64,control.task_deadline_ns)!=LSQ_OK);
 cleanup(b);
}
static void retirement_entry_lifetime(void) {
 memset(&mock,0,sizeof(mock));test_clock=1000000000;
 CHECK(lsq_control_init(&control,ID,test_clock+100000)==LSQ_OK);
 pthread_mutex_lock(&control.publication);
 pthread_t t;CHECK(pthread_create(&t,NULL,retire_thread,&control)==0);
 unsigned spins=0;
 while(atomic_load_explicit(&control.retire_entries,memory_order_acquire)==0&&spins++<1000000)sched_yield();
 CHECK(atomic_load(&control.retire_entries)==1);
 CHECK(!close_retire_gate_locked(&control)&&atomic_load(&control.initialized));
 pthread_mutex_unlock(&control.publication);CHECK(pthread_join(t,NULL)==0);
 CHECK(atomic_load(&control.retired)&&atomic_load(&control.retire_entries)==0);
 CHECK(lsq_control_destroy(&control)==LSQ_OK);
 CHECK(!atomic_load(&control.initialized)&&atomic_load(&control.retire_entries)==LSQ_RETIRE_CLOSED);
 /* Storage still owned here; a late caller must not touch the destroyed mutex. */
 lsq_control_retire(&control);
 CHECK(atomic_load(&control.retire_entries)==LSQ_RETIRE_CLOSED);
}
static void admission_clock_receipt(void) {
 LsqBank *b=fresh(LSQ_HTP_F32_IO_F16_MATH,F_NONE,LSQ_OK);LsqKernel k=lsq_bank_kernel(b);
 mock.fault=F_EXPIRE_AFTER_ADMISSION;double x[32]={0},y[64];
 CHECK(k.dense(b,0,x,32,y,64,control.task_deadline_ns)==LSQ_OK);
 const LsqDenseReceipt *r=lsq_bank_last_receipt(b);
 CHECK(r->output_accepted&&!r->output_discarded&&r->admission_ns<control.task_deadline_ns);
 CHECK(r->deadline_expired&&r->finished_ns==control.task_deadline_ns);
 CHECK(!k.current(b,control.task_deadline_ns));
 /* A numeric publication was admitted before expiry; later lsq_step/current must reject it. */
 mock.fault=F_NONE;cleanup(b);
}
static void omitted_output_negative(void) {
 LsqPrecision profiles[]={LSQ_HTP_F32_IO_F16_MATH,LSQ_HTP_F16_IO_F16_MATH};
 int faults[]={F_NO_OUTPUT,F_MISSING_LAST_OUTPUT};
 for(unsigned p=0;p<2;p++)for(unsigned f=0;f<2;f++){
  LsqBank *b=fresh(profiles[p],F_NONE,LSQ_OK);LsqKernel k=lsq_bank_kernel(b);
  mock.fault=faults[f];double input[32]={0},output[64];for(unsigned i=0;i<64;i++)output[i]=777;
  CHECK(k.dense(b,0,input,32,output,64,control.task_deadline_ns)==LSQ_NONFINITE);
  const LsqDenseReceipt *r=lsq_bank_last_receipt(b);
  CHECK(r->execute_rc==0&&r->profile_complete&&r->positive_3004_count==1);
  CHECK(r->output_discarded&&!r->output_accepted&&!r->output_payload_finite);
  CHECK(r->output_elements==64&&r->finite_output_elements==(f==0?0u:63u));
  for(unsigned i=0;i<64;i++)CHECK(output[i]==777);
  LsqFailure failure;CHECK(lsq_bank_failure(b,&failure)==LSQ_OK&&failure.code==LSQ_NONFINITE&&!strcmp(failure.stage,"dense_output_nonfinite"));
  CHECK(atomic_load(&control.retired)&&!lsq_bank_cleanup_known(b));
  mock.fault=F_NONE;cleanup(b);
 }
}
int main(void) {
 positive(LSQ_HTP_F32_IO_F16_MATH);positive(LSQ_HTP_F16_IO_F16_MATH);
 construction_failures();execution_failures();ownership();retirement_entry_lifetime();admission_clock_receipt();omitted_output_negative();
 printf("{\"schema\":\"hepta.leased-qnn.synthetic-api-qualification.v1\",\"passed\":true,"
  "\"host_assertions\":%u,\"real_qnn_runtime_loaded\":false,\"actual_graph_finalize_executed\":false,"
  "\"synthetic_provider_and_profile\":true,\"phone_operations\":0,"
  "\"precision_request_count\":2,\"no_precision_fallback\":true,"
  "\"late_or_retired_outputs_discarded\":true,\"context_free_before_static_storage_free\":true}\n",checks);
 return 0;
}
