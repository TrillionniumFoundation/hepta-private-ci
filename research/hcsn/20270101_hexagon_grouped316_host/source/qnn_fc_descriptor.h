#ifndef HEPTA_QNN_FC_DESCRIPTOR_CANDIDATE_H
#define HEPTA_QNN_FC_DESCRIPTOR_CANDIDATE_H
#include <stdbool.h>
#include "QnnInterface.h"
#include "HTP/QnnHtpGraph.h"
#include "grouped_dense.h"
/* A descriptor/graph-construction candidate only. It grants no runtime admission
 * and does not reuse the frozen CUSTOM_SCALAR_FP32 profile or receipts. */
typedef struct {
  Qnn_Tensor_t tensor[4];
  Qnn_OpConfig_t op;
  QnnHtpGraph_CustomConfig_t precision;
  QnnGraph_Config_t config;
  const QnnGraph_Config_t *configs[2];
  uint32_t dims[4][2];
  uint16_t weights[HG_MAX_COEFFICIENTS], bias[HG_MAX_ROWS];
  char names[4][48], node_name[48];
  unsigned group, rows, cols;
} HgFcDescriptor;
int hg_fc_describe(HgFcDescriptor *, unsigned group, const HgPacked *);
int hg_fc_add_to_owned_graph(const QNN_INTERFACE_VER_TYPE *, Qnn_BackendHandle_t,
                             Qnn_GraphHandle_t, HgFcDescriptor *, HgCurrent,
                             void *, uint64_t original_deadline);
#endif
