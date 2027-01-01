#ifndef HEPTA_HTPG_BACKEND_H
#define HEPTA_HTPG_BACKEND_H
#include <stdint.h>
#include <stddef.h>
#define HTPG_WEIGHTS 39368u
#define HTPG_MODEL_SHA "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
#define HTPG_HEAD_SHA "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
#define HTPG_BACKEND_NAME "QNN237-HTP-custom-scalar-FP32-six-group"
#define HTPG_SDK_BUILD "v2.37.0.250724175447_124859"
/* LsqDenseReceipt fields are copied explicitly by the real backend. */
typedef struct {
 unsigned group, requested_profile, tensor_bits, math_bits, graph_nodes, graph_tensors;
 unsigned output_elements, finite_output_elements;
 int math_contract_documented, hardware_precision_observed, output_payload_finite;
 uint64_t execute_rc, profile_rc, started_ns, returned_ns, admission_ns, finished_ns;
 unsigned profile_events, positive_3004_count;
 uint64_t positive_3004_us[128];
 int profile_complete, output_accepted, output_discarded, retired, deadline_expired;
 int hardware_execute_observed;
} HtpgPhysical;
typedef struct {
 uint64_t event_id, physical_sequence, admission_ns;
 unsigned logical_slot, group, row_offset, rows;
 int physical_fresh, output_admitted, code;
} HtpgSlice;
typedef struct {
 int code, physical_fresh, artifact_pins_verified, runtime_current;
 char stage[64];
 HtpgPhysical physical;
 uint64_t physical_sequence,event_id;
 unsigned event_logical_slices,event_physical_executions;
 int slice_present,event_finished;
 HtpgSlice slice;
 int bank_closed, control_destroyed, runtime_closed, cleanup_known;
 int backend_failure_recorded, cleanup_failure_recorded;
 uint64_t backend_qnn_rc, cleanup_qnn_rc;
 char backend_failure_stage[64], cleanup_failure_stage[64];
} HtpgBackendResult;
typedef struct HtpgBackend HtpgBackend;
/* Allocates control/storage only: no loader, environment, QNN or DSP work. */
int htpg_backend_allocate(const char *binding, uint64_t task_boot, HtpgBackend **out);
int htpg_backend_validate_weights(const float *flat, size_t length);
int htpg_backend_open(HtpgBackend *, const char *native_dir, const char *dsp_dir,
                      uint64_t open_boot, uint64_t open_mono, HtpgBackendResult *);
int htpg_backend_begin_event(HtpgBackend *,uint64_t admitted_event_id,uint64_t original_event_boot,
                              uint64_t original_event_mono,HtpgBackendResult *);
int htpg_backend_finish_event(HtpgBackend *,uint64_t admitted_event_id,uint64_t original_event_boot,
                               uint64_t original_event_mono,HtpgBackendResult *);
int htpg_backend_dense(HtpgBackend *, uint64_t admitted_event_id,unsigned slot, const double *input, unsigned count,
                       double *output, unsigned rows, uint64_t event_boot,
                       uint64_t event_mono, HtpgBackendResult *);
void htpg_backend_retire(HtpgBackend *);
int htpg_backend_close(HtpgBackend *, HtpgBackendResult *);
/* Only after close reports cleanup_known; no implicit QNN shutdown here. */
int htpg_backend_destroy(HtpgBackend *);
#endif
