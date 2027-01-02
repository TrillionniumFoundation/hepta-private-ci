/* Actual QNN 2.37 backend. This unit has no HOST compute implementation. */
#define _GNU_SOURCE
#include "htpg_backend.h"
#include "htp_process_lease.h"
#include "htpa_scope.h"
#include "grouped_runtime.h"
#include "hgq_bank.h"
#include <pthread.h>
#include <stdatomic.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct HtpgBackend {
 HgqpRuntime runtime;
 HgqControl control;
 HgqBank *bank;
 atomic_int retired, control_ready;
 uint64_t task_boot;
 char binding[65];
 int opened, attempted, lease_held, cleanup_known;
 uint64_t event_id,event_boot,event_mono,group_sequence[6];
 unsigned event_logical,event_physical;
 int event_active;
};
/* One process lease is shared by old11 and grouped6 in the combined artifact. */
static int take_environment(HtpgBackend *b) {
 int ok=htp_process_lease_take(b);if(ok)b->lease_held=1;return ok;
}
static int release_environment(HtpgBackend *b) {
 if(!b->lease_held)return 1;
 int ok=htp_process_lease_release(b);if(ok)b->lease_held=0;return ok;
}
static int end_result(HtpgBackend *b, HtpgBackendResult *r, int rc, const char *stage) {
 r->code = rc;
 if (!r->stage[0]) snprintf(r->stage, sizeof(r->stage), "%s", stage);
 if (b) {
  r->event_id=b->event_id;r->event_logical_slices=b->event_logical;r->event_physical_executions=b->event_physical;
  r->bank_closed = b->bank == NULL;
  r->control_destroyed = !atomic_load_explicit(&b->control_ready, memory_order_acquire);
  r->runtime_closed = b->runtime.cleanup_known;
  r->cleanup_known = b->cleanup_known;
  if (b->bank) {
   HgqFailure failure;
   if (hgq_bank_failure(b->bank, &failure) == LSQ_OK) {
    r->backend_failure_recorded = failure.recorded;
    r->backend_qnn_rc = failure.qnn_rc;
    snprintf(r->backend_failure_stage, sizeof(r->backend_failure_stage), "%s", failure.stage);
    r->cleanup_failure_recorded = failure.cleanup_failure_recorded;
    r->cleanup_qnn_rc = failure.cleanup_qnn_rc;
    snprintf(r->cleanup_failure_stage, sizeof(r->cleanup_failure_stage), "%s", failure.cleanup_stage);
   }
  }
  if (!r->backend_failure_recorded && b->runtime.stage[0]) {
   r->backend_failure_recorded = 1;
   r->backend_qnn_rc = b->runtime.last_rc;
   snprintf(r->backend_failure_stage, sizeof(r->backend_failure_stage), "%s", b->runtime.stage);
  }
  if (!r->cleanup_failure_recorded && b->runtime.cleanup_stage[0]) {
   r->cleanup_failure_recorded = 1;
   r->cleanup_qnn_rc = b->runtime.cleanup_rc;
   snprintf(r->cleanup_failure_stage, sizeof(r->cleanup_failure_stage), "%s", b->runtime.cleanup_stage);
  }
 }
 return rc;
}
static int bits_equal(float a, float b) {
 uint32_t x, y; memcpy(&x, &a, sizeof(x)); memcpy(&y, &b, sizeof(y)); return x == y;
}
int htpg_backend_validate_weights(const float *flat, size_t length) {
 if (!flat || length != HTPG_WEIGHTS) return LSQ_ARGUMENT;
 size_t cursor = 0;
 for (unsigned slot = 0; slot < 11; slot++) {
  const float *w, *bias; unsigned rows, cols;
  if (lsq_parameter(slot, &w, &bias, &rows, &cols) || !w || !bias ||
      rows != (slot < 9 ? 64u : 28u) || cols != (slot == 0 ? 32u : slot < 9 ? 64u : 71u)) return LSQ_IDENTITY;
  for (unsigned i = 0; i < rows * cols; i++) {
   if (cursor >= length || !isfinite(flat[cursor]) || !isfinite(w[i]) || !bits_equal(flat[cursor++], w[i])) return LSQ_IDENTITY;
  }
  for (unsigned i = 0; i < rows; i++) {
   if (slot < 9) {
    if (cursor >= length || !isfinite(flat[cursor]) || !isfinite(bias[i]) || !bits_equal(flat[cursor++], bias[i])) return LSQ_IDENTITY;
   } else if (!bits_equal(bias[i], 0.0f)) return LSQ_IDENTITY;
  }
  if (slot == 10) for (unsigned row = 0; row < 28; row++) for (unsigned col = 0; col < 71; col++) {
   if ((row < 21 || row > 23 || col == 68 || col == 69) && w[row * 71 + col] != 0.0f) return LSQ_IDENTITY;
  }
 }
 return cursor == length ? LSQ_OK : LSQ_IDENTITY;
}
int htpg_backend_allocate(const char *binding, uint64_t task_boot, HtpgBackend **out) {
 if (!out) return LSQ_ARGUMENT;
 *out = NULL;
 if (!binding || strlen(binding) != 64 || !task_boot) return LSQ_ARGUMENT;
 HtpgBackend *b = calloc(1, sizeof(*b));
 if (!b) return LSQ_ARGUMENT;
 atomic_init(&b->retired, 0); atomic_init(&b->control_ready, 0);
 memcpy(b->binding, binding, 65); b->task_boot = task_boot;
 hgqp_runtime_init(&b->runtime);
 *out = b;
 return LSQ_OK;
}
void htpg_backend_retire(HtpgBackend *b) {
 if (!b) return;
 atomic_store_explicit(&b->retired, 1, memory_order_release);
 if (atomic_load_explicit(&b->control_ready, memory_order_acquire)) hgq_control_retire(&b->control);
}
static void fresh_raw(HtpgBackend *b, uint64_t before, HtpgBackendResult *result) {
 /* Generation advances only where the actual bank publishes a new receipt. */
 uint64_t after = hgq_bank_receipt_sequence(b->bank);
 if (before == UINT64_MAX || after != before + 1) return;
 const HgqPhysicalReceipt *r = hgq_bank_last_receipt(b->bank);
 if (!r) return;
 HtpgPhysical *d = &result->physical;
#define COPY(field) d->field = r->field
 COPY(group); COPY(requested_profile); COPY(tensor_bits); COPY(math_bits);
 COPY(graph_nodes); COPY(graph_tensors); COPY(output_elements); COPY(finite_output_elements);
 COPY(math_contract_documented); COPY(hardware_precision_observed); COPY(output_payload_finite);
 COPY(execute_rc); COPY(profile_rc); COPY(started_ns); COPY(returned_ns); COPY(admission_ns); COPY(finished_ns);
 COPY(profile_events); COPY(positive_3004_count); COPY(profile_complete);
 COPY(output_accepted); COPY(output_discarded); COPY(retired); COPY(deadline_expired); COPY(hardware_execute_observed);
#undef COPY
 memcpy(d->positive_3004_us, r->positive_3004_us, sizeof(d->positive_3004_us));
 result->physical_sequence=after;result->physical_fresh = 1;
}
static int raw_eligible(const HtpgBackendResult *r, unsigned slot, unsigned rows) {
 const HtpgPhysical *q = &r->physical;
 if (!r->physical_fresh || q->group != slot || q->requested_profile != LSQ_HTP_CUSTOM_SCALAR_F32 ||
     q->tensor_bits != 32 || q->math_bits != 32 || !q->math_contract_documented ||
     q->hardware_precision_observed || q->graph_nodes != 1 || q->graph_tensors != 4 ||
     q->output_elements != rows || q->finite_output_elements != rows || !q->output_payload_finite ||
     q->execute_rc || q->profile_rc || !q->profile_complete || !q->hardware_execute_observed ||
     !q->output_accepted || q->output_discarded || q->retired || q->deadline_expired ||
     !q->started_ns || q->returned_ns < q->started_ns || q->admission_ns < q->returned_ns ||
     q->finished_ns < q->admission_ns || !q->profile_events || q->profile_events > 512 ||
     !q->positive_3004_count || q->positive_3004_count > 128) return 0;
 for (unsigned i = 0; i < q->positive_3004_count; i++) if (!q->positive_3004_us[i]) return 0;
 return 1;
}
int htpg_backend_open(HtpgBackend *b, const char *native_dir, const char *dsp_dir,
                      uint64_t open_boot, uint64_t open_mono, HtpgBackendResult *r) {
 memset(r, 0, sizeof(*r));
 if (!b || b->attempted) return end_result(b, r, LSQ_STATE_REJECTED, "open_once");
 b->attempted = 1;
 if (!htpa_scope_enter(b->task_boot, open_boot, open_mono, &b->retired))
  return end_result(b, r, LSQ_RETIRED_OR_DEADLINE, "original_open_clocks");
 int rc = hgq_control_init(&b->control, b->binding, b->task_boot);
 if (rc == LSQ_OK) {
  atomic_store_explicit(&b->control_ready, 1, memory_order_release);
  if (atomic_load_explicit(&b->retired, memory_order_acquire)) hgq_control_retire(&b->control);
 }
 if (rc != LSQ_OK) { htpa_scope_leave(); return end_result(b, r, rc, "control_init"); }
 if (!take_environment(b)) { htpa_scope_leave(); return end_result(b, r, LSQ_STATE_REJECTED, "process_environment_owned"); }
 if (!hgqp_runtime_open(&b->runtime, native_dir, dsp_dir, b->task_boot, open_boot, open_mono)) {
  htpa_scope_leave(); return end_result(b, r, LSQ_QNN_FAILURE, b->runtime.stage);
 }
 r->artifact_pins_verified = 1;
 rc = hgq_bank_open(b->runtime.provider, b->runtime.backend, b->runtime.device,
                    &b->control, LSQ_HTP_CUSTOM_SCALAR_F32, open_boot, &b->bank);
 if (rc == LSQ_OK) {
  double actual[32];
  uint64_t before = hgq_bank_receipt_sequence(b->bank);
  rc = hgq_bank_affine_check(b->bank, open_boot, actual);
  fresh_raw(b, before, r);
  if (rc == LSQ_OK && !raw_eligible(r, 6, 32)) rc = LSQ_PROFILE_REJECTED;
 }
 r->runtime_current = hgqp_runtime_current(&b->runtime) && htpa_scope_current(open_boot);
 if (rc == LSQ_OK && !r->runtime_current) rc = LSQ_RETIRED_OR_DEADLINE;
 b->opened = rc == LSQ_OK;
 if (rc != LSQ_OK) htpg_backend_retire(b);
 htpa_scope_leave();
 return end_result(b, r, rc, rc == LSQ_OK ? "open_affine_ready" : "open_not_admitted");
}
static unsigned group_for_slot(unsigned slot){
 unsigned group=0;while(group+1<HG_GROUPS&&hg_shapes[group+1].first_slot<=slot)group++;return group;
}
static void copy_slice(HtpgBackendResult *r,const HgqSliceReceipt *s){
 if(!s)return;
 r->slice.event_id=s->event_id;r->slice.physical_sequence=s->physical_sequence;r->slice.admission_ns=s->admission_ns;
 r->slice.logical_slot=s->logical_slot;r->slice.group=s->group;r->slice.row_offset=s->row_offset;r->slice.rows=s->rows;
 r->slice.physical_fresh=s->physical_fresh;r->slice.output_admitted=s->output_admitted;r->slice.code=s->code;r->slice_present=1;
}
int htpg_backend_begin_event(HtpgBackend *b,uint64_t event,uint64_t boot,uint64_t mono,HtpgBackendResult *r){
 memset(r,0,sizeof(*r));
 if(!b||!b->opened||!b->bank||b->event_active||!event||event<=b->event_id)
  return end_result(b,r,LSQ_STATE_REJECTED,"admitted_event_identity");
 if(!htpa_scope_enter(b->task_boot,boot,mono,&b->retired))return end_result(b,r,LSQ_RETIRED_OR_DEADLINE,"original_event_clocks");
 int rc=hgqp_runtime_current(&b->runtime)?LSQ_OK:LSQ_IDENTITY;
 if(rc==LSQ_OK)rc=hgq_bank_begin_event(b->bank,event,boot);
 r->runtime_current=hgqp_runtime_current(&b->runtime)&&htpa_scope_current(boot);r->artifact_pins_verified=r->runtime_current;
 if(rc==LSQ_OK&&!r->runtime_current)rc=LSQ_RETIRED_OR_DEADLINE;
 if(rc==LSQ_OK){b->event_id=event;b->event_boot=boot;b->event_mono=mono;b->event_logical=b->event_physical=0;memset(b->group_sequence,0,sizeof(b->group_sequence));b->event_active=1;}
 else htpg_backend_retire(b);
 htpa_scope_leave();return end_result(b,r,rc,rc==LSQ_OK?"admitted_event_bound":"event_not_admitted");
}
int htpg_backend_dense(HtpgBackend *b,uint64_t event,unsigned slot,const double *input,unsigned count,
                       double *output,unsigned rows,uint64_t boot,uint64_t mono,HtpgBackendResult *r){
 memset(r,0,sizeof(*r));
 if(!b||!b->opened||!b->bank||!b->event_active||event!=b->event_id||boot!=b->event_boot||mono!=b->event_mono||slot>=11||slot!=b->event_logical)
  return end_result(b,r,LSQ_STATE_REJECTED,"event_or_logical_slice_mismatch");
 if(!htpa_scope_enter(b->task_boot,boot,mono,&b->retired))return end_result(b,r,LSQ_RETIRED_OR_DEADLINE,"original_event_clocks");
 int rc=hgqp_runtime_current(&b->runtime)?LSQ_OK:LSQ_IDENTITY;
 unsigned group=group_for_slot(slot);const HgShape *shape=&hg_shapes[group];int first=slot==shape->first_slot;
 if(rc==LSQ_OK){
  r->artifact_pins_verified=1;LsqKernel k=hgq_bank_kernel(b->bank);uint64_t before=hgq_bank_receipt_sequence(b->bank);
  rc=k.dense&&k.current&&k.current(k.opaque,boot)?k.dense(k.opaque,slot,input,count,output,rows,boot):LSQ_STATE_REJECTED;
  fresh_raw(b,before,r);copy_slice(r,hgq_bank_last_slice(b->bank));
  const HtpgSlice *s=&r->slice;
  if(rc==LSQ_OK&&(!r->slice_present||s->code||!s->output_admitted||s->event_id!=event||s->logical_slot!=slot||s->group!=group||s->rows!=rows||s->row_offset!=(slot-shape->first_slot)*rows||s->admission_ns>=boot||s->physical_fresh!=first||r->physical_fresh!=first))rc=LSQ_PROFILE_REJECTED;
  if(rc==LSQ_OK&&first){
   if(!raw_eligible(r,group,shape->slices*shape->rows_per_slice)||s->physical_sequence!=r->physical_sequence||b->event_physical!=group)rc=LSQ_PROFILE_REJECTED;
   else b->group_sequence[group]=r->physical_sequence;
  }else if(rc==LSQ_OK&&(!b->group_sequence[group]||s->physical_sequence!=b->group_sequence[group]))rc=LSQ_PROFILE_REJECTED;
 }
 r->runtime_current=hgqp_runtime_current(&b->runtime)&&htpa_scope_current(boot);
 if(rc==LSQ_OK&&!r->runtime_current)rc=LSQ_RETIRED_OR_DEADLINE;
 if(rc==LSQ_OK){b->event_logical++;if(first)b->event_physical++;}
 else htpg_backend_retire(b);
 htpa_scope_leave();return end_result(b,r,rc,rc==LSQ_OK?"logical_slice_admitted":"logical_slice_not_admitted");
}
int htpg_backend_finish_event(HtpgBackend *b,uint64_t event,uint64_t boot,uint64_t mono,HtpgBackendResult *r){
 memset(r,0,sizeof(*r));
 if(!b||!b->opened||!b->bank||!b->event_active||event!=b->event_id||boot!=b->event_boot||mono!=b->event_mono||b->event_logical!=11||b->event_physical!=6)
  return end_result(b,r,LSQ_STATE_REJECTED,"event_not_complete");
 if(!htpa_scope_enter(b->task_boot,boot,mono,&b->retired))return end_result(b,r,LSQ_RETIRED_OR_DEADLINE,"original_event_clocks");
 int rc=hgqp_runtime_current(&b->runtime)?hgq_bank_finish_event(b->bank):LSQ_IDENTITY;
 r->runtime_current=hgqp_runtime_current(&b->runtime)&&htpa_scope_current(boot);r->artifact_pins_verified=r->runtime_current;
 if(rc==LSQ_OK&&!r->runtime_current)rc=LSQ_RETIRED_OR_DEADLINE;
 if(rc==LSQ_OK){b->event_active=0;r->event_finished=1;}
 else htpg_backend_retire(b);
 htpa_scope_leave();return end_result(b,r,rc,rc==LSQ_OK?"eleven_slices_six_executions_finished":"finish_not_admitted");
}
int htpg_backend_close(HtpgBackend *b, HtpgBackendResult *r) {
 memset(r, 0, sizeof(*r));
 if (!b) return end_result(b, r, LSQ_ARGUMENT, "missing_backend");
 if (b->cleanup_known) return end_result(b, r, LSQ_OK, "already_closed");
 htpg_backend_retire(b);
 if (b->bank) {
  int rc = hgq_bank_close(b->bank);
  if (rc != LSQ_OK || !hgq_bank_cleanup_known(b->bank)) return end_result(b, r, LSQ_CLEANUP_PENDING, "bank_cleanup_pending");
  rc = hgq_bank_destroy(b->bank);
  if (rc != LSQ_OK) return end_result(b, r, LSQ_CLEANUP_PENDING, "bank_destroy_pending");
  b->bank = NULL;
 }
 if (atomic_load_explicit(&b->control_ready, memory_order_acquire)) {
  if (hgq_control_destroy(&b->control) != LSQ_OK) return end_result(b, r, LSQ_CLEANUP_PENDING, "control_drain_pending");
  atomic_store_explicit(&b->control_ready, 0, memory_order_release);
 }
 if (!hgqp_runtime_close(&b->runtime)) return end_result(b, r, LSQ_CLEANUP_PENDING, "runtime_cleanup_pending");
 if (!release_environment(b)) return end_result(b, r, LSQ_CLEANUP_PENDING, "environment_lease_mismatch");
 b->cleanup_known = 1; b->opened = 0;
 return end_result(b, r, LSQ_OK, "owned_cleanup_completed");
}
int htpg_backend_destroy(HtpgBackend *b) {
 if (!b || !b->cleanup_known || b->bank || b->lease_held ||
     atomic_load_explicit(&b->control_ready, memory_order_acquire)) return LSQ_CLEANUP_PENDING;
 memset(b, 0, sizeof(*b)); free(b); return LSQ_OK;
}
