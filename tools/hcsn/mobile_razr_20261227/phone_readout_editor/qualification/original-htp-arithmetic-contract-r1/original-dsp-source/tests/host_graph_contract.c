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
 MockGraph graphs[12];unsigned graphs_created,finalized,validated,nodes,tensors,executes,profiles_created,profiles_freed,contexts_freed;
 unsigned precision_requests[2];LsqPrecision selected;int fault,context_live,profile_live;
 unsigned fail_slot;LsqControl *control;LsqBank *bank;
} Mock;
static Mock mock;
static const char *ID="5555555555555555555555555555555555555555555555555555555555555555";
enum {F_NONE,F_GRAPH,F_TENSOR,F_VALIDATE,F_ADD,F_FINALIZE,F_EXECUTE,F_NO_PROFILE,F_PROFILE_READ,
 F_BAD_UNIT,F_CYCLE,F_PROFILE_FREE,F_CONTEXT_FREE,F_RETIRE_IN_EXEC,F_EXPIRE_IN_EXEC,F_CLOSE_IN_EXEC,F_EXPIRE_AFTER_ADMISSION,F_NO_OUTPUT,F_MISSING_LAST_OUTPUT,F_FORCE_HALF,F_FORCE_FMA};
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
 mock.precision_requests[0]++;
 if(mock.fault==F_GRAPH&&mock.graphs_created==mock.fail_slot)return 1;
 CHECK(mock.graphs_created<12);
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
 CHECK(t->v1.dataType==QNN_DATATYPE_FLOAT_32&&t->v1.rank==4&&t->v1.dimensions[0]==1&&t->v1.dimensions[1]==1);
 const float *w,*bias;unsigned rows,cols,i=g->count;float aw[32],ab[32];
 if(g->slot<11)CHECK(lsq_parameter(g->slot,&w,&bias,&rows,&cols)==0);
 else{rows=32;cols=32;for(unsigned j=0;j<32;j++){aw[j]=j%4==2?1.0f-0x1p-23f:1.0f;ab[j]=j%4==2?-1.0f:j%4==3?-0x1p-12f:0x1p-12f;}w=aw;bias=ab;}
 const unsigned weight_rows=g->slot==11?1:rows;
 if(i==0){CHECK(t->v1.type==QNN_TENSOR_TYPE_APP_WRITE&&t->v1.dimensions[2]==1&&t->v1.dimensions[3]==cols);CHECK(!t->v1.clientBuf.data&&t->v1.clientBuf.dataSize==0);}
 if(i==1){CHECK(t->v1.type==QNN_TENSOR_TYPE_STATIC&&t->v1.dimensions[2]==weight_rows&&t->v1.dimensions[3]==cols);CHECK(t->v1.clientBuf.dataSize==weight_rows*cols*4&&values_match(t->v1.clientBuf.data,w,weight_rows*cols,0));}
 if(i==2){CHECK(t->v1.type==QNN_TENSOR_TYPE_STATIC&&t->v1.dimensions[2]==1&&t->v1.dimensions[3]==rows);CHECK(t->v1.clientBuf.dataSize==rows*4&&values_match(t->v1.clientBuf.data,bias,rows,0));}
 if(i==3){CHECK(t->v1.type==QNN_TENSOR_TYPE_APP_READ&&t->v1.dimensions[2]==1&&t->v1.dimensions[3]==rows);CHECK(!t->v1.clientBuf.data&&t->v1.clientBuf.dataSize==0);}
 t->v1.id=1000+g->slot*4+i;g->t[i]=*t;g->count++;mock.tensors++;return QNN_SUCCESS;
}
static int op_ok(Qnn_OpConfig_t op){
 if(op.version!=QNN_OPCONFIG_VERSION_1||!op.v1.name||strcmp(op.v1.packageName,"hepta.Fp32Probe")||
    op.v1.numOfInputs!=3||op.v1.numOfOutputs!=1||op.v1.numOfParams!=0)return 0;
 unsigned slot=(op.v1.outputTensors[0].v1.id-1003)/4;if(slot>=12)return 0;
 unsigned base=1000+slot*4;
 if(strcmp(op.v1.typeName,slot==11?"Affine32Fp32":"Dense316Fp32"))return 0;
 if(op.v1.inputTensors[0].v1.id!=base+(slot==11?0:1)||op.v1.inputTensors[1].v1.id!=base+(slot==11?1:0)||op.v1.inputTensors[2].v1.id!=base+2)return 0;
 return op.v1.outputTensors[0].v1.id==base+3;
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
 CHECK(b==(void *)1&&level==QNN_PROFILE_LEVEL_BASIC&&!mock.profile_live);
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
 unsigned rows=g->t[3].v1.dimensions[3],cols=g->t[0].v1.dimensions[3];
 CHECK(in->v1.dataType==QNN_DATATYPE_FLOAT_32&&in->v1.clientBuf.dataSize==cols*4&&out->v1.clientBuf.dataSize==rows*4);
 const float *w=g->t[1].v1.clientBuf.data,*bias=g->t[2].v1.clientBuf.data,*x=in->v1.clientBuf.data;
 for(unsigned r=0;r<rows;r++){
  float y;
  if(g->slot==11){float product=w[r]*x[r];y=product+bias[r];if(mock.fault==F_FORCE_FMA)y=fmaf(w[r],x[r],bias[r]);}
  else{float sum=0;for(unsigned j=0;j<cols;j++){float product=w[r*cols+j]*x[j];sum=sum+product;}y=sum+bias[r];}
  if(mock.fault==F_FORCE_HALF)y=lsq_half_to_float(lsq_float_to_half(y));
  if(mock.fault==F_NO_OUTPUT||(mock.fault==F_MISSING_LAST_OUTPUT&&r+1==rows))continue;
  ((float*)out->v1.clientBuf.data)[r]=y;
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
int main(void){
 LsqBank *b=fresh(LSQ_HTP_CUSTOM_SCALAR_F32,F_NONE,LSQ_OK);
 CHECK(mock.graphs_created==12&&mock.finalized==12&&mock.validated==12&&mock.nodes==12&&mock.tensors==48);
 double actual[32];CHECK(lsq_bank_affine_check(b,control.task_deadline_ns,actual)==LSQ_OK);
 CHECK(actual[0]==1.0+0x1p-12&&actual[1]==1.0+0x1p-11&&actual[2]==0&&actual[3]==-1.0-0x1p-12);
 LsqKernel k=lsq_bank_kernel(b);
 for(unsigned slot=0;slot<11;slot++){
  const float *w,*bias;unsigned rows,cols;CHECK(lsq_parameter(slot,&w,&bias,&rows,&cols)==0);
  double x[71]={0},y[64];x[cols-1]=1;
  CHECK(k.dense(b,slot,x,cols,y,rows,control.task_deadline_ns)==LSQ_OK);
  for(unsigned row=0;row<rows;row++)CHECK(y[row]==(double)(float)(w[row*cols+cols-1]+bias[row]));
  const LsqDenseReceipt *r=lsq_bank_last_receipt(b);
  CHECK(r->tensor_bits==32&&r->math_bits==32&&!r->hardware_precision_observed&&r->output_payload_finite&&r->profile_complete&&r->positive_3004_count==1);
 }
 CHECK(mock.executes==12);cleanup(b);
 const int faults[]={F_FORCE_HALF,F_FORCE_FMA,F_NO_OUTPUT,F_MISSING_LAST_OUTPUT,F_EXPIRE_IN_EXEC,F_NO_PROFILE};
 const int codes[]={LSQ_PROFILE_REJECTED,LSQ_PROFILE_REJECTED,LSQ_NONFINITE,LSQ_NONFINITE,LSQ_RETIRED_OR_DEADLINE,LSQ_PROFILE_REJECTED};
 for(unsigned i=0;i<6;i++){
  b=fresh(LSQ_HTP_CUSTOM_SCALAR_F32,F_NONE,LSQ_OK);mock.fault=faults[i];
  CHECK(lsq_bank_affine_check(b,control.task_deadline_ns,actual)==codes[i]);
  CHECK(atomic_load(&control.retired));CHECK(mock.executes==1);
  mock.fault=F_NONE;cleanup(b);
 }
 b=fresh(LSQ_HTP_CUSTOM_SCALAR_F32,F_ADD,LSQ_QNN_FAILURE);CHECK(b&&!lsq_bank_cleanup_known(b));mock.fault=F_NONE;cleanup(b);
 memset(&mock,0,sizeof(mock));test_clock=1000000000;
 CHECK(lsq_control_init(&control,ID,test_clock+100000)==LSQ_OK);mock.control=&control;
 QnnInterface_t p=provider();b=NULL;
 CHECK(lsq_bank_open(&p,(void*)1,(void*)2,&control,LSQ_HTP_F32_IO_F16_MATH,control.task_deadline_ns,&b)==LSQ_UNSUPPORTED&&!b&&mock.graphs_created==0);
 CHECK(lsq_bank_open(&p,(void*)1,(void*)2,&control,LSQ_HTP_CUSTOM_SCALAR_F32,control.task_deadline_ns+1,&b)==LSQ_RETIRED_OR_DEADLINE&&!b);
 CHECK(lsq_control_destroy(&control)==LSQ_OK);
 printf("{\"schema\":\"hepta.custom-scalar.host-graph-contract.v1\",\"passed\":true,\"host_assertions\":%u,\"actual_qnn_runtime_loaded\":false,\"actual_htp_executed\":false,\"synthetic_profile_only\":true,\"rank4_geometry\":true,\"dense_weight_input_bias_order\":true,\"affine_fp16_and_fma_negatives\":true,\"unwritten_output_rejected\":true,\"same_deadline_enforced\":true,\"partial_context_cleanup_checked\":true}\n",(unsigned)atomic_load(&checks));
 return 0;
}
