#include "qnn_fc_descriptor.h"
#include "QnnOpDef.h"
#include "lsq_half.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

int hg_fc_describe(HgFcDescriptor *d, unsigned g, const HgPacked *p) {
  if (!d || !p || g >= HG_GROUPS || p->cols != hg_shapes[g].cols ||
      p->rows != hg_shapes[g].slices * hg_shapes[g].rows_per_slice) return LSQ_ARGUMENT;
  memset(d, 0, sizeof(*d)); d->group = g; d->rows = p->rows; d->cols = p->cols;
  for (unsigned i = 0; i < p->rows * p->cols; i++) {
    if (!isfinite(p->weight[i])) return LSQ_NONFINITE;
    d->weights[i] = lsq_float_to_half(p->weight[i]);
    if (!isfinite(lsq_half_to_float(d->weights[i]))) return LSQ_NONFINITE;
  }
  for (unsigned i = 0; i < p->rows; i++) {
    if (!isfinite(p->bias[i])) return LSQ_NONFINITE;
    d->bias[i] = lsq_float_to_half(p->bias[i]);
    if (!isfinite(lsq_half_to_float(d->bias[i]))) return LSQ_NONFINITE;
  }
  d->dims[0][0] = 1; d->dims[0][1] = p->cols;
  d->dims[1][0] = p->rows; d->dims[1][1] = p->cols;
  d->dims[2][0] = p->rows;
  d->dims[3][0] = 1; d->dims[3][1] = p->rows;
  for (unsigned i = 0; i < 4; i++) {
    Qnn_Tensor_t t = QNN_TENSOR_INIT;
    snprintf(d->names[i], sizeof(d->names[i]), "hepta_candidate_group_%u_tensor_%u", g, i);
    t.v1.name = d->names[i]; t.v1.type = i == 0 ? QNN_TENSOR_TYPE_APP_WRITE : i == 3 ? QNN_TENSOR_TYPE_APP_READ : QNN_TENSOR_TYPE_STATIC;
    t.v1.dataType = QNN_DATATYPE_FLOAT_16; t.v1.rank = i == 2 ? 1 : 2;
    t.v1.dimensions = d->dims[i]; t.v1.memType = QNN_TENSORMEMTYPE_RAW;
    t.v1.clientBuf.data = i == 1 ? d->weights : i == 2 ? d->bias : NULL;
    t.v1.clientBuf.dataSize = i == 1 ? 2 * p->rows * p->cols : i == 2 ? 2 * p->rows : 0;
    d->tensor[i] = t;
  }
  snprintf(d->node_name, sizeof(d->node_name), "hepta_candidate_fp16_group_%u", g);
  Qnn_OpConfig_t op = QNN_OPCONFIG_INIT;
  op.v1.name = d->node_name; op.v1.packageName = QNN_OP_PACKAGE_NAME_QTI_AISW;
  op.v1.typeName = QNN_OP_FULLY_CONNECTED; op.v1.numOfInputs = 3;
  op.v1.inputTensors = d->tensor; op.v1.numOfOutputs = 1;
  op.v1.outputTensors = &d->tensor[3]; d->op = op;
  d->precision.option = QNN_HTP_GRAPH_CONFIG_OPTION_PRECISION;
  d->precision.precision = QNN_PRECISION_FLOAT16;
  QnnGraph_Config_t config = QNN_GRAPH_CONFIG_INIT;
  config.option = QNN_GRAPH_CONFIG_OPTION_CUSTOM; config.customConfig = &d->precision;
  d->config = config; d->configs[0] = &d->config; d->configs[1] = NULL;
  return LSQ_OK;
}

int hg_fc_add_to_owned_graph(const QNN_INTERFACE_VER_TYPE *a, Qnn_BackendHandle_t backend,
                             Qnn_GraphHandle_t graph, HgFcDescriptor *d, HgCurrent current,
                             void *opaque, uint64_t deadline) {
  if (!a || !backend || !graph || !d || !current || !deadline ||
      !a->tensorCreateGraphTensor || !a->backendValidateOpConfig || !a->graphAddNode) return LSQ_ARGUMENT;
  for (unsigned i = 0; i < 4; i++) {
    if (!current(opaque, deadline)) return LSQ_RETIRED_OR_DEADLINE;
    if (a->tensorCreateGraphTensor(graph, &d->tensor[i]) != QNN_SUCCESS) return LSQ_QNN_FAILURE;
  }
  if (!current(opaque, deadline)) return LSQ_RETIRED_OR_DEADLINE;
  if (a->backendValidateOpConfig(backend, d->op) != QNN_SUCCESS) return LSQ_QNN_FAILURE;
  if (!current(opaque, deadline)) return LSQ_RETIRED_OR_DEADLINE;
  if (a->graphAddNode(graph, d->op) != QNN_SUCCESS) return LSQ_QNN_FAILURE;
  return current(opaque, deadline) ? LSQ_OK : LSQ_RETIRED_OR_DEADLINE;
}
