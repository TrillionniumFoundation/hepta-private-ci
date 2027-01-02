/* Compile against the installed pinned QNN headers; API callbacks are HOST
 * fakes. This validates descriptors and failure propagation, not vendor support. */
#include "qnn_fc_descriptor.h"
#include "QnnOpDef.h"
#include "QnnSdkBuildId.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
static unsigned checks, failures, tensors, validates, nodes, group;
static int live = 1, reject = 0;
static void ck(int p) { checks++; if (!p) failures++; }
static int current(void *unused, uint64_t d) { (void)unused; return live && d == 99; }
static int no_execute(void *a,unsigned b,const HgPacked *c,const float *d,float *e,uint64_t f) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f;return LSQ_UNSUPPORTED; }
static Qnn_ErrorHandle_t tensor(Qnn_GraphHandle_t graph, Qnn_Tensor_t *t) {
  ck(graph != NULL && t != NULL); ck(t->v1.dataType == QNN_DATATYPE_FLOAT_16);
  ck(t->v1.rank == (tensors % 4 == 2 ? 1 : 2)); ck(t->v1.memType == QNN_TENSORMEMTYPE_RAW);
  t->v1.id = ++tensors; return QNN_SUCCESS;
}
static Qnn_ErrorHandle_t validate(Qnn_BackendHandle_t backend, Qnn_OpConfig_t op) {
  validates++; ck(backend != NULL); ck(!strcmp(op.v1.packageName, QNN_OP_PACKAGE_NAME_QTI_AISW));
  ck(!strcmp(op.v1.typeName, QNN_OP_FULLY_CONNECTED)); ck(op.v1.numOfInputs == 3 && op.v1.numOfOutputs == 1);
  const HgShape *s = &hg_shapes[group];
  ck(op.v1.inputTensors[0].v1.dimensions[0] == 1 && op.v1.inputTensors[0].v1.dimensions[1] == s->cols);
  ck(op.v1.inputTensors[1].v1.dimensions[0] == s->slices*s->rows_per_slice && op.v1.inputTensors[1].v1.dimensions[1] == s->cols);
  ck(op.v1.inputTensors[2].v1.dimensions[0] == s->slices*s->rows_per_slice);
  ck(op.v1.outputTensors[0].v1.dimensions[1] == s->slices*s->rows_per_slice);
  ck(op.v1.inputTensors[1].v1.clientBuf.dataSize == 2*s->slices*s->rows_per_slice*s->cols);
  return reject ? 1 : QNN_SUCCESS;
}
static Qnn_ErrorHandle_t node(Qnn_GraphHandle_t graph, Qnn_OpConfig_t op) { ck(graph != NULL && op.v1.inputTensors[0].v1.id > 0); nodes++; return QNN_SUCCESS; }
int main(void) {
  HgOwner *o = calloc(1, sizeof(*o)); HgFcDescriptor *d = calloc(1, sizeof(*d));
  if (!o || !d) return 64;
  ck(!strcmp(QNN_SDK_BUILD_ID,"v2.37.0.250724175447_124859"));
  ck(hg_pack(o,no_execute,current,NULL)==LSQ_OK);
  QNN_INTERFACE_VER_TYPE api; memset(&api,0,sizeof(api));
  api.tensorCreateGraphTensor=tensor; api.backendValidateOpConfig=validate; api.graphAddNode=node;
  for(group=0;group<HG_GROUPS;group++) {
    ck(hg_fc_describe(d,group,&o->group[group])==LSQ_OK);
    ck(d->config.option == QNN_GRAPH_CONFIG_OPTION_CUSTOM && d->config.customConfig == &d->precision);
    ck(d->precision.option == QNN_HTP_GRAPH_CONFIG_OPTION_PRECISION && d->precision.precision == QNN_PRECISION_FLOAT16);
    ck(d->configs[0] == &d->config && d->configs[1] == NULL);
    ck(hg_fc_add_to_owned_graph(&api,(void*)1,(void*)2,d,current,NULL,99)==LSQ_OK);
  }
  ck(tensors==24 && validates==6 && nodes==6);
  live=0; unsigned before=tensors;
  ck(hg_fc_add_to_owned_graph(&api,(void*)1,(void*)2,d,current,NULL,99)==LSQ_RETIRED_OR_DEADLINE && tensors==before);
  live=1; reject=1; group=5; before=nodes;
  ck(hg_fc_add_to_owned_graph(&api,(void*)1,(void*)2,d,current,NULL,99)==LSQ_QNN_FAILURE && nodes==before);
  ck(hg_fc_describe(d,6,&o->group[0])==LSQ_ARGUMENT);
  printf("{\"schema\":\"hepta.grouped316.qnn-descriptor-host.v1\",\"passed\":%s,\"checks\":%u,\"failures\":%u,\"qnn_headers\":\"2.37.0.250724\",\"actual_vendor_backend_loaded\":false,\"backend_io_support_qualified\":false,\"hmx_executed\":false,\"phone_operations\":0}\n",failures?"false":"true",checks,failures);
  free(o);free(d);return failures?1:0;
}
