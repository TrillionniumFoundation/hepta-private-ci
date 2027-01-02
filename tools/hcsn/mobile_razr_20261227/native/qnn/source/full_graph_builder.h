/* Numerical graph only. All non-static definition buffers are null. */
#define FULL_MAX_TENSORS 256
typedef struct FullGraph {
  QNN_INTERFACE_VER_TYPE *api;
  Qnn_BackendHandle_t backend;
  Qnn_GraphHandle_t graph;
  unsigned count, nodes;
  Qnn_Tensor_t tensors[FULL_MAX_TENSORS];
  uint32_t dims[FULL_MAX_TENSORS][2];
  uint16_t constants[FULL_MAX_TENSORS][32];
  int features,state_b,state_a,drive_w,drive_b,time_w,time_b,gate_w,gate_b,head_w,head_b;
  int next_b,next_a,heads;
} FullGraph;

static int full_tensor(FullGraph *g,const char *name,Qnn_TensorType_t type,
                       Qnn_DataType_t dtype,unsigned rank,unsigned d0,unsigned d1,
                       const void *data,unsigned bytes) {
  if(!native_graph_continue())return -1;
  if(g->count>=FULL_MAX_TENSORS || rank<1 || rank>2) return -1;
  if((type==QNN_TENSOR_TYPE_STATIC)!=(data!=NULL) || (!data && bytes)) return -1;
  unsigned id=g->count++;
  g->dims[id][0]=d0;g->dims[id][1]=d1;
  Qnn_Tensor_t t=QNN_TENSOR_INIT;
  t.v1.name=name;t.v1.type=type;t.v1.dataType=dtype;
  t.v1.rank=rank;t.v1.dimensions=g->dims[id];t.v1.memType=QNN_TENSORMEMTYPE_RAW;
  t.v1.clientBuf.data=(void *)data;t.v1.clientBuf.dataSize=bytes;
  Qnn_ErrorHandle_t rc=g->api->tensorCreateGraphTensor(g->graph,&t);
  if(rc!=QNN_SUCCESS){event("full_tensor_create",rc);failure("full_tensor",name);return -1;}
  g->tensors[id]=t;return (int)id;
}
static int full_constant(FullGraph *g,const char *name,uint16_t bits) {
  if(g->count>=FULL_MAX_TENSORS)return -1;
  uint16_t *values=g->constants[g->count];for(unsigned i=0;i<32;i++)values[i]=bits;
  return full_tensor(g,name,QNN_TENSOR_TYPE_STATIC,QNN_DATATYPE_FLOAT_16,2,1,32,values,64);
}
static int full_op(FullGraph *g,const char *name,const char *type,unsigned count,
                   int a,int b,int c,unsigned width,Qnn_DataType_t dtype,Qnn_TensorType_t out_type) {
  if(!native_graph_continue())return -1;
  if(count<1||count>3)return -1;
  int ids[3]={a,b,c};Qnn_Tensor_t inputs[3];
  for(unsigned i=0;i<count;i++){
    if(ids[i]<0||(unsigned)ids[i]>=g->count)return -1;
    inputs[i]=g->tensors[ids[i]];
  }
  int output=full_tensor(g,name,out_type,dtype,2,1,width,NULL,0);
  if(output<0)return -1;
  Qnn_OpConfig_t op=QNN_OPCONFIG_INIT;
  op.v1.name=name;op.v1.packageName=QNN_OP_PACKAGE_NAME_QTI_AISW;op.v1.typeName=type;
  op.v1.numOfInputs=count;op.v1.inputTensors=inputs;
  op.v1.numOfOutputs=1;op.v1.outputTensors=&g->tensors[output];
  Qnn_ErrorHandle_t rc=g->api->backendValidateOpConfig(g->backend,op);
  if(rc!=QNN_SUCCESS){event("full_validate_op",rc);failure("full_validate_node",name);return -1;}
  if(!native_graph_continue())return -1;
  rc=g->api->graphAddNode(g->graph,op);
  if(rc!=QNN_SUCCESS){event("full_add_node",rc);failure("full_add_node_name",name);return -1;}
  g->nodes++;return output;
}

#include "full_graph_nodes.h"

static int build_full_graph(FullGraph *g,const uint16_t weights[4092]) {
  g->features=full_tensor(g,"features",QNN_TENSOR_TYPE_APP_WRITE,QNN_DATATYPE_FLOAT_16,2,1,32,NULL,0);
  g->state_b=full_tensor(g,"state_b",QNN_TENSOR_TYPE_APP_WRITE,QNN_DATATYPE_FLOAT_16,2,1,32,NULL,0);
  g->state_a=full_tensor(g,"state_a",QNN_TENSOR_TYPE_APP_WRITE,QNN_DATATYPE_FLOAT_16,2,1,32,NULL,0);
  if(g->features<0||g->state_b<0||g->state_a<0)return 0;
#define FULL_W(field,offset,rows) g->field=full_tensor(g,#field,QNN_TENSOR_TYPE_STATIC,QNN_DATATYPE_FLOAT_16,2,rows,32,weights+offset,rows*32*2);if(g->field<0)return 0
#define FULL_B(field,offset,rows) g->field=full_tensor(g,#field,QNN_TENSOR_TYPE_STATIC,QNN_DATATYPE_FLOAT_16,1,rows,0,weights+offset,rows*2);if(g->field<0)return 0
  FULL_W(drive_w,0,32);FULL_B(drive_b,1024,32);
  FULL_W(time_w,1056,32);FULL_B(time_b,2080,32);
  FULL_W(gate_w,2112,32);FULL_B(gate_b,3136,32);
  FULL_W(head_w,3168,28);FULL_B(head_b,4064,28);
#undef FULL_W
#undef FULL_B
  return build_full_nodes(g);
}
