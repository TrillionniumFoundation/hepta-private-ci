#ifndef HEPTA_LEASED_QNN_BANK_H
#define HEPTA_LEASED_QNN_BANK_H
#include "lsq_model.h"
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
} LsqControl;
typedef struct {
 unsigned slot,requested_profile,tensor_bits,math_bits,graph_nodes,graph_tensors;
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
} LsqDenseReceipt;
typedef struct {
 int recorded,qnn_rc_present,code;
 unsigned slot,requested_profile;
 uint64_t qnn_rc;
 char stage[48];
 int cleanup_failure_recorded;
 uint64_t cleanup_qnn_rc;
 char cleanup_stage[32];
} LsqFailure;
typedef struct LsqBank LsqBank;
/* runtime_core is a caller-verified identity binding native artifact, SDK and precision profile.
 * This numerical component does not create App/HIA authority or verify that external admission. */
/* Caller retains control storage until all external callers have joined, even after destroy.
 * destroy closes the retire-entry gate; it does not free this caller-owned storage. */
int lsq_control_init(LsqControl *,const char *runtime_core,uint64_t original_task_deadline_ns);
void lsq_control_retire(LsqControl *);
int lsq_control_destroy(LsqControl *);
/* The caller must keep its admitted provider/backend/device/libraries alive until cleanup_known.
 * This component owns only its new QNN context, eleven graphs, static buffers and profiles. */
int lsq_bank_open(const QnnInterface_t *,Qnn_BackendHandle_t,Qnn_DeviceHandle_t,
                  LsqControl *,LsqPrecision,uint64_t original_open_deadline_ns,LsqBank **);
LsqKernel lsq_bank_kernel(LsqBank *);
int lsq_bank_affine_check(LsqBank *,uint64_t original_deadline_ns,double actual[32]);
int lsq_bank_close(LsqBank *);
int lsq_bank_cleanup_known(const LsqBank *);
int lsq_bank_destroy(LsqBank *);
const LsqDenseReceipt *lsq_bank_last_receipt(const LsqBank *);
/* Same owner only; preserves first failure and separately first failed cleanup call. */
int lsq_bank_failure(const LsqBank *,LsqFailure *);
/* Advances only after this bank publishes one actual new LsqDenseReceipt. */
uint64_t lsq_bank_receipt_sequence(const LsqBank *);
unsigned lsq_bank_graph_count(const LsqBank *);
#endif
