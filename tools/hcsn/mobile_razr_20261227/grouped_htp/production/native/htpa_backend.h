#ifndef HEPTA_HTPA_BACKEND_H
#define HEPTA_HTPA_BACKEND_H
#include <stdint.h>
#include <stddef.h>
#define HTPA_WEIGHTS 39368u
#define HTPA_MODEL_SHA "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
#define HTPA_HEAD_SHA "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
#define HTPA_BACKEND_NAME "QNN237-HTP-custom-scalar-FP32"
#define HTPA_SDK_BUILD "v2.37.0.250724175447_124859"
/* LsqDenseReceipt fields are copied explicitly by the real backend. */
typedef struct {
 unsigned slot, requested_profile, tensor_bits, math_bits, graph_nodes, graph_tensors;
 unsigned output_elements, finite_output_elements;
 int math_contract_documented, hardware_precision_observed, output_payload_finite;
 uint64_t execute_rc, profile_rc, started_ns, returned_ns, admission_ns, finished_ns;
 unsigned profile_events, positive_3004_count;
 uint64_t positive_3004_us[128];
 int profile_complete, output_accepted, output_discarded, retired, deadline_expired;
 int hardware_execute_observed;
} HtpaRaw;
typedef struct {
 int code, raw_fresh, artifact_pins_verified, runtime_current;
 char stage[64];
 HtpaRaw raw;
 int bank_closed, control_destroyed, runtime_closed, cleanup_known;
 int backend_failure_recorded, cleanup_failure_recorded;
 uint64_t backend_qnn_rc, cleanup_qnn_rc;
 char backend_failure_stage[64], cleanup_failure_stage[64];
} HtpaBackendResult;
typedef struct HtpaBackend HtpaBackend;
/* Allocates control/storage only: no loader, environment, QNN or DSP work. */
int htpa_backend_allocate(const char *binding, uint64_t task_boot, HtpaBackend **out);
int htpa_backend_validate_weights(const float *flat, size_t length);
int htpa_backend_open(HtpaBackend *, const char *native_dir, const char *dsp_dir,
                      uint64_t open_boot, uint64_t open_mono, HtpaBackendResult *);
int htpa_backend_dense(HtpaBackend *, unsigned slot, const double *input, unsigned count,
                       double *output, unsigned rows, uint64_t event_boot,
                       uint64_t event_mono, HtpaBackendResult *);
void htpa_backend_retire(HtpaBackend *);
int htpa_backend_close(HtpaBackend *, HtpaBackendResult *);
/* Only after close reports cleanup_known; no implicit QNN shutdown here. */
int htpa_backend_destroy(HtpaBackend *);
#endif
