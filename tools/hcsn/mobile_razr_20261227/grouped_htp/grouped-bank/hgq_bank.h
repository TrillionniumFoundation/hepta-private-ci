#ifndef HEPTA_GROUPED_QNN237_BANK_H
#define HEPTA_GROUPED_QNN237_BANK_H
#include "lsq_model.h"
#include "grouped_dense.h"
#include "QnnInterface.h"
#include <pthread.h>
#include <stdatomic.h>
#include <sys/types.h>
typedef struct {
 pthread_mutex_t publication;
 atomic_int retired;
 atomic_uint retire_entries;
 unsigned live_banks,active_calls;
 pid_t owner_pid,owner_tid;
 uint64_t task_deadline_ns;
 char runtime_core[65];
 atomic_int initialized;
} HgqControl;
typedef struct {
 unsigned group,requested_profile,tensor_bits,math_bits,graph_nodes,graph_tensors;
 unsigned output_elements,finite_output_elements;
 int math_contract_documented,hardware_precision_observed,output_payload_finite;
 uint64_t execute_rc,profile_rc,started_ns,returned_ns,admission_ns,finished_ns;
 unsigned profile_events,positive_3004_count;
 uint64_t positive_3004_us[128];
 int profile_complete,output_accepted,output_discarded,retired,deadline_expired;
 int hardware_execute_observed;
 /* admission_ns is the single publication guard sample; finished_ns is later bookkeeping.
  * deadline_expired describes finished_ns, not the publication guard.
  * Custom scalar math is source/ELF-bound FP32; hardware_precision_observed is not inferred from I/O bits. */
} HgqPhysicalReceipt;
typedef struct {
 int recorded,qnn_rc_present,code;
 unsigned group,requested_profile;
 uint64_t qnn_rc;
 char stage[48];
 int cleanup_failure_recorded;
 uint64_t cleanup_qnn_rc;
 char cleanup_stage[32];
} HgqFailure;
typedef struct HgqBank HgqBank;
/* runtime_core is a caller-verified identity binding native artifact, SDK and precision profile.
 * This numerical component does not create App/HIA authority or verify that external admission. */
/* Caller retains control storage until all external callers have joined, even after destroy.
 * destroy closes the retire-entry gate; it does not free this caller-owned storage. */
int hgq_control_init(HgqControl *,const char *runtime_core,uint64_t original_task_deadline_ns);
void hgq_control_retire(HgqControl *);
int hgq_control_destroy(HgqControl *);
/* The caller must keep its admitted provider/backend/device/libraries alive until cleanup_known.
 * This component owns only its new QNN context, six physical graphs plus one affine probe, static buffers and profiles. */
int hgq_bank_open(const QnnInterface_t *,Qnn_BackendHandle_t,Qnn_DeviceHandle_t,
                  HgqControl *,LsqPrecision,uint64_t original_open_deadline_ns,HgqBank **);
LsqKernel hgq_bank_kernel(HgqBank *);
int hgq_bank_affine_check(HgqBank *,uint64_t original_deadline_ns,double actual[32]);
int hgq_bank_close(HgqBank *);
int hgq_bank_cleanup_known(const HgqBank *);
int hgq_bank_destroy(HgqBank *);
const HgqPhysicalReceipt *hgq_bank_last_receipt(const HgqBank *);
/* Same owner only; preserves first failure and separately first failed cleanup call. */
int hgq_bank_failure(const HgqBank *,HgqFailure *);
/* Advances once per physical execution attempt, never for a cached logical slice. */
uint64_t hgq_bank_receipt_sequence(const HgqBank *);
unsigned hgq_bank_graph_count(const HgqBank *);

/* Native ABI v2: logical slices reference one physical receipt, without copying its
 * profile as another execution. This candidate grants no App/HIA authority. */
#define HGQ_RECEIPT_SCHEMA "hepta.htp-six-group.native.v2"
#define HGQ_BACKEND_NAME "QNN237-HTP-custom-scalar-FP32-six-group-candidate"
typedef struct {
 uint64_t event_id, physical_sequence, admission_ns;
 unsigned logical_slot, group, row_offset, rows;
 int physical_fresh, output_admitted, code;
} HgqSliceReceipt;
int hgq_bank_begin_event(HgqBank *, uint64_t event_id, uint64_t original_deadline_ns);
int hgq_bank_finish_event(HgqBank *);
const HgqSliceReceipt *hgq_bank_last_slice(const HgqBank *);
#endif
