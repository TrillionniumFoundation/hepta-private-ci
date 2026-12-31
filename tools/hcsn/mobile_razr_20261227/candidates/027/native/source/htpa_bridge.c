#define _GNU_SOURCE
#include "htpa_bridge.h"
#include "htpa_scope.h"
#include "lsq_model.h"
#include <pthread.h>
#include <stdatomic.h>
#include <math.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
#define SESSION_SLOTS 8u
typedef enum { ALLOCATED, OPENING, OPEN, FAILED, CLOSING, CLOSED } Phase;
typedef struct {
 int64_t id;
 uint64_t call_sequence, event_sequence;
 unsigned references;
 int busy, closing, uid, pid, tid;
 atomic_int retired;
 Phase phase;
 char native_dir[HTPA_PATH], dsp_dir[HTPA_PATH], binding[65];
 char task_json[HTPA_JSON_ID], generation_json[HTPA_JSON_ID];
 uint64_t task_boot, open_boot, open_mono, event_boot, event_mono;
 int64_t task_ms, open_ms, event_ms;
 int active_event, next_slot, pins, cleanup_known;
 uint64_t dense_invocations, dense_accepted, dense_events, hardware_receipts, positive_events;
 uint64_t affine_completed, affine_positive;
 HtpaBackend *backend;
 HtpaBackendResult cleanup;
} Session;
static pthread_mutex_t registry_lock = PTHREAD_MUTEX_INITIALIZER;
static Session *sessions[SESSION_SLOTS];
static int64_t next_id = 1;
typedef struct { char *p; size_t n, capacity; int ok; } Json;
typedef struct {
 Session *s;
 uint64_t sequence;
 const char *operation, *stage;
 int code, owns_busy, weight_index, slot;
 HtpaStart started;
 HtpaBackendResult backend;
} Call;
static const char *boolean(int value) { return value ? "true" : "false"; }
static void append(Json *j, const char *format, ...) {
 if (!j->ok) return;
 va_list ap; va_start(ap, format);
 int n = vsnprintf(j->p + j->n, j->capacity - j->n, format, ap);
 va_end(ap);
 if (n < 0 || (size_t)n >= j->capacity - j->n) { j->ok = 0; return; }
 j->n += (size_t)n;
}
HtpaStart htpa_start(void) {
 HtpaStart s = {htpa_boottime_ns(), htpa_monotonic_ns(), (int)getuid(), (int)getpid(), (int)syscall(SYS_gettid)};
 return s;
}
static int hash_ok(const char *p) {
 if (!p || strnlen(p, 65) != 64) return 0;
 for (unsigned i = 0; i < 64; i++) if (!((p[i] >= '0' && p[i] <= '9') || (p[i] >= 'a' && p[i] <= 'f'))) return 0;
 return 1;
}
static int elapsed_boot(int64_t ms, uint64_t *boot) {
 if (ms <= 0 || ms > INT64_MAX / INT64_C(1000000)) return 0;
 *boot = (uint64_t)ms * UINT64_C(1000000); return 1;
}
static int path_ok(const char *p) {
 return p && p[0] == '/' && strnlen(p, HTPA_PATH) < HTPA_PATH && !strchr(p, ':') && !strchr(p, ';');
}
/* Every UTF-16 code unit is escaped. Java identity, including surrogate pairs, is exact. */
static int id_json(const uint16_t *value, size_t count, char out[HTPA_JSON_ID]) {
 if (!value || !count || count > HTPA_ID_UNITS) return 0;
 static const char hex[] = "0123456789abcdef";
 size_t n = 0; out[n++] = '"';
 for (size_t i = 0; i < count; i++) {
  uint16_t v = value[i]; out[n++] = '\\'; out[n++] = 'u';
  out[n++] = hex[(v >> 12) & 15]; out[n++] = hex[(v >> 8) & 15];
  out[n++] = hex[(v >> 4) & 15]; out[n++] = hex[v & 15];
 }
 out[n++] = '"'; out[n] = 0; return 1;
}
static int clocks_current(Session *s, uint64_t boot, uint64_t mono) {
 uint64_t b = htpa_boottime_ns(), m = htpa_monotonic_ns();
 return b && m && boot && mono && boot <= s->task_boot && b < boot && b < s->task_boot && m < mono &&
        !atomic_load_explicit(&s->retired, memory_order_acquire);
}
static int is_owner(Session *s, HtpaStart call) {
 return s && s->uid == call.uid && s->pid == call.pid && s->tid == call.tid &&
        call.uid == (int)getuid() && call.pid == (int)getpid() && call.tid == (int)syscall(SYS_gettid);
}
static void raw_json(Json *j, const HtpaRaw *r) {
 append(j, "{\"slot\":%u,\"requested_profile\":%u,\"tensor_bits\":%u,\"math_bits\":%u,\"graph_nodes\":%u,\"graph_tensors\":%u,", r->slot, r->requested_profile, r->tensor_bits, r->math_bits, r->graph_nodes, r->graph_tensors);
 append(j, "\"output_elements\":%u,\"finite_output_elements\":%u,\"math_contract_documented\":%s,\"hardware_precision_observed\":%s,\"output_payload_finite\":%s,", r->output_elements, r->finite_output_elements, boolean(r->math_contract_documented), boolean(r->hardware_precision_observed), boolean(r->output_payload_finite));
 append(j, "\"execute_rc\":%" PRIu64 ",\"profile_rc\":%" PRIu64 ",\"started_ns\":%" PRIu64 ",\"returned_ns\":%" PRIu64 ",\"admission_ns\":%" PRIu64 ",\"finished_ns\":%" PRIu64 ",", r->execute_rc, r->profile_rc, r->started_ns, r->returned_ns, r->admission_ns, r->finished_ns);
 append(j, "\"profile_events\":%u,\"positive_3004_count\":%u,\"positive_3004_us\":[", r->profile_events, r->positive_3004_count);
 unsigned n = r->positive_3004_count <= 128 ? r->positive_3004_count : 128;
 for (unsigned i = 0; i < n; i++) append(j, "%s%" PRIu64, i ? "," : "", r->positive_3004_us[i]);
 append(j, "],\"profile_complete\":%s,\"output_accepted\":%s,\"output_discarded\":%s,\"retired\":%s,\"deadline_expired\":%s,\"hardware_execute_observed\":%s}", boolean(r->profile_complete), boolean(r->output_accepted), boolean(r->output_discarded), boolean(r->retired), boolean(r->deadline_expired), boolean(r->hardware_execute_observed));
}
/* Called with registry_lock; snapshots never race cross-thread retirement. */
static void serialize(Call *c, HtpaResult *out) {
 Session empty; memset(&empty, 0, sizeof(empty));
 atomic_init(&empty.retired, 1); empty.phase = FAILED;
 strcpy(empty.task_json, "\"\""); strcpy(empty.generation_json, "\"\"");
 Session *s = c->s ? c->s : &empty;
 uint64_t finished_boot = htpa_boottime_ns(), finished_mono = htpa_monotonic_ns();
 if (!c->started.boot || !c->started.mono || finished_boot < c->started.boot || finished_mono < c->started.mono) {
  c->code = LSQ_RETIRED_OR_DEADLINE; c->stage = "call_clock_invalid";
 }
 if (c->code != LSQ_OK) { out->output_elements = 0; memset(out->values, 0, sizeof(out->values)); }
 out->code = c->code;
 Json j = {out->json, 0, sizeof(out->json), 1};
 const char *phases[] = {"allocated", "opening", "open", "failed", "closing", "closed"};
 append(&j, "{\"schema\":\"hepta.htp-dense-jni.receipt.v1\",\"operation\":\"%s\",\"success\":%s,\"code\":%d,\"stage\":\"%s\",", c->operation, boolean(c->code == LSQ_OK), c->code, c->stage);
 append(&j, "\"session_id\":%" PRId64 ",\"call_sequence\":%" PRIu64 ",\"phase\":\"%s\",", s->id, c->sequence, phases[s->phase]);
 append(&j, "\"task_id\":%s,\"worker_generation\":%s,\"app_uid\":%d,\"owner_pid\":%d,\"owner_tid\":%d,\"caller_pid\":%d,\"caller_tid\":%d,", s->task_json, s->generation_json, s->uid, s->pid, s->tid, c->started.pid, c->started.tid);
 append(&j, "\"started_boottime_ns\":%" PRIu64 ",\"finished_boottime_ns\":%" PRIu64 ",\"started_monotonic_ns\":%" PRIu64 ",\"finished_monotonic_ns\":%" PRIu64 ",", c->started.boot, finished_boot, c->started.mono, finished_mono);
 append(&j, "\"retired\":%s,\"cleanup_known\":%s,\"owner_thread\":%s,\"app_uid_verified\":%s,\"authority_granted\":false,\"business_state_committed\":false,\"cpu_dense_fallback\":false,", boolean(atomic_load_explicit(&s->retired, memory_order_acquire)), boolean(s->cleanup_known), boolean(is_owner(c->s, c->started)), boolean(c->s && s->uid >= 10000 && s->uid == c->started.uid));
 append(&j, "\"runtime_binding_sha256\":\"%s\",\"model_sha256\":\"%s\",\"phone_head_sha256\":\"%s\",", s->binding, HTPA_MODEL_SHA, HTPA_HEAD_SHA);
 append(&j, "\"task_deadline_elapsed_ms\":%" PRId64 ",\"task_deadline_boottime_ns\":%" PRIu64 ",", s->task_ms, s->task_boot);
 append(&j, "\"open_deadline_monotonic_ns\":%" PRIu64 ",\"open_deadline_elapsed_ms\":%" PRId64 ",\"open_deadline_boottime_ns\":%" PRIu64 ",", s->open_mono, s->open_ms, s->open_boot);
 append(&j, "\"event_sequence\":%" PRIu64 ",\"event_deadline_monotonic_ns\":%" PRIu64 ",\"event_deadline_elapsed_ms\":%" PRId64 ",\"event_deadline_boottime_ns\":%" PRIu64 ",", s->event_sequence, s->event_mono, s->event_ms, s->event_boot);
 append(&j, "\"active_event\":%s,\"next_slot\":%d,\"weight_index\":%d,\"slot\":%d,\"raw_receipt_fresh\":%s,\"raw_receipt\":", boolean(s->active_event), s->next_slot, c->weight_index, c->slot, boolean(c->backend.raw_fresh));
 if (c->backend.raw_fresh) raw_json(&j, &c->backend.raw); else append(&j, "null");
 append(&j, ",\"output_accepted\":%s,\"output_elements\":%u,", boolean(c->code == LSQ_OK && out->output_elements > 0), out->output_elements);
 append(&j, "\"dense_invocations\":%" PRIu64 ",\"dense_results_accepted\":%" PRIu64 ",\"dense_events_completed\":%" PRIu64 ",\"hardware_execute_receipts\":%" PRIu64 ",\"positive_3004_events\":%" PRIu64 ",\"affine_checks_completed\":%" PRIu64 ",\"affine_positive_3004_events\":%" PRIu64 ",", s->dense_invocations, s->dense_accepted, s->dense_events, s->hardware_receipts, s->positive_events, s->affine_completed, s->affine_positive);
 append(&j, "\"backend\":\"%s\",\"sdk_build\":\"%s\",\"artifact_pins_verified\":%s,\"hardware_precision_observed\":false,\"hardware_fp32_math_claimed\":false,\"nested_profile_times_summed\":false,", HTPA_BACKEND_NAME, HTPA_SDK_BUILD, boolean(s->pins));
 const HtpaBackendResult *clean = &s->cleanup;
 append(&j, "\"cleanup\":{\"bank_closed\":%s,\"control_destroyed\":%s,\"runtime_closed\":%s,\"environment_released\":%s,\"pending\":%s,\"backend_failure_recorded\":%s,\"cleanup_failure_recorded\":%s,\"backend_failure_stage\":\"%s\",\"cleanup_failure_stage\":\"%s\"}}", boolean(clean->bank_closed), boolean(clean->control_destroyed), boolean(clean->runtime_closed), boolean(s->cleanup_known), boolean(!s->cleanup_known), boolean(clean->backend_failure_recorded), boolean(clean->cleanup_failure_recorded), clean->backend_failure_stage, clean->cleanup_failure_stage);
 if (!j.ok) {
  /* Capacity is checked against maximum UTF-16 identities and all 128 raw events. */
  out->code = LSQ_ARGUMENT; out->output_elements = 0; memset(out->values, 0, sizeof(out->values));
  snprintf(out->json, sizeof(out->json), "{\"schema\":\"hepta.htp-dense-jni.receipt.v1\",\"success\":false,\"code\":1,\"stage\":\"receipt_capacity\",\"cleanup_known\":false}");
  if (c->s) atomic_store_explicit(&c->s->retired, 1, memory_order_release);
 }
}
static Call acquire(int64_t id, const char *operation, int owner_required, HtpaStart start) {
 Call c; memset(&c, 0, sizeof(c));
 c.operation = operation; c.stage = "registry_identity"; c.code = LSQ_IDENTITY;
 c.weight_index = -1; c.slot = -1; c.started = start;
 pthread_mutex_lock(&registry_lock);
 for (unsigned i = 0; i < SESSION_SLOTS; i++) if (sessions[i] && sessions[i]->id == id) { c.s = sessions[i]; break; }
 if (c.s) {
  Session *s = c.s; s->references++;
  if (s->call_sequence < INT64_MAX) c.sequence = ++s->call_sequence;
  else { c.code = LSQ_STATE_REJECTED; c.stage = "call_sequence_exhausted"; }
  int caller_matches = start.uid == s->uid && start.pid == s->pid &&
      start.uid == (int)getuid() && start.pid == (int)getpid() && start.tid == (int)syscall(SYS_gettid);
  if (c.sequence && caller_matches && (!owner_required || is_owner(s, start))) {
   c.code = LSQ_OK; c.stage = "admitted_registry_owner";
   if (s->closing && s->phase != CLOSED && strcmp(operation, "close")) {
    c.code = LSQ_CLEANUP_PENDING; c.stage = "registry_draining";
   } else if (owner_required) {
    if (s->busy) { c.code = LSQ_CLEANUP_PENDING; c.stage = "owner_call_active"; }
    else { s->busy = 1; c.owns_busy = 1; }
   }
  } else if (c.sequence) { c.code = caller_matches ? LSQ_WRONG_THREAD : LSQ_IDENTITY; c.stage = "owner_thread_required"; }
 }
 pthread_mutex_unlock(&registry_lock);
 return c;
}
static void finish(Call *c, HtpaResult *out) {
 pthread_mutex_lock(&registry_lock);
 serialize(c, out);
 if (c->s) { if (c->owns_busy) c->s->busy = 0; c->s->references--; }
 pthread_mutex_unlock(&registry_lock);
}
static void retire_failure(Call *c, int code, const char *stage) {
 c->code = code; c->stage = stage;
 if (!c->s || !c->owns_busy) return;
 pthread_mutex_lock(&registry_lock);
 atomic_store_explicit(&c->s->retired, 1, memory_order_release);
 c->s->active_event = 0;
 if (c->s->phase != CLOSED && c->s->phase != CLOSING) c->s->phase = FAILED;
 HtpaBackend *backend = c->s->backend;
 pthread_mutex_unlock(&registry_lock);
 htpa_backend_retire(backend);
}
int64_t htpa_allocate(const HtpaAllocate *a, int *code) {
 int local_code = LSQ_ARGUMENT; if (!code) code = &local_code; *code = LSQ_ARGUMENT;
 if (!a || !path_ok(a->native_dir) || !path_ok(a->dsp_dir) || !hash_ok(a->binding_sha) ||
     !a->stem_sha || strcmp(a->stem_sha, HTPA_MODEL_SHA) || !a->head_sha || strcmp(a->head_sha, HTPA_HEAD_SHA) ||
     a->expected_uid < 10000 || a->expected_uid != (int)getuid()) return 0;
 uint64_t task_boot;
 if (!elapsed_boot(a->task_deadline_elapsed_ms, &task_boot) || !htpa_boottime_ns() || htpa_boottime_ns() >= task_boot) return 0;
 *code = htpa_backend_validate_weights(a->weights, a->weight_count);
 if (*code != LSQ_OK) return 0;
 Session *s = calloc(1, sizeof(*s));
 if (!s) { *code = LSQ_ARGUMENT; return 0; }
 atomic_init(&s->retired, 0);
 if (!id_json(a->task_id, a->task_units, s->task_json) || !id_json(a->worker_generation, a->generation_units, s->generation_json)) { free(s); *code = LSQ_ARGUMENT; return 0; }
 strcpy(s->native_dir, a->native_dir); strcpy(s->dsp_dir, a->dsp_dir); memcpy(s->binding, a->binding_sha, 65);
 s->uid = (int)getuid(); s->pid = (int)getpid(); s->tid = (int)syscall(SYS_gettid);
 s->task_ms = a->task_deadline_elapsed_ms; s->task_boot = task_boot; s->phase = ALLOCATED;
 *code = htpa_backend_allocate(s->binding, task_boot, &s->backend);
 if (*code != LSQ_OK) { free(s); return 0; }
 pthread_mutex_lock(&registry_lock);
 int slot = -1;
 for (unsigned i = 0; i < SESSION_SLOTS; i++) if (!sessions[i]) { slot = (int)i; break; }
 if (slot < 0) for (unsigned i = 0; i < SESSION_SLOTS; i++) if (sessions[i]->phase == CLOSED && !sessions[i]->references && !sessions[i]->busy) { slot = (int)i; break; }
 uint64_t now = htpa_boottime_ns();
 if (slot >= 0 && next_id > 0 && next_id < INT64_MAX && now && now < task_boot) {
  if (sessions[slot]) { memset(sessions[slot], 0, sizeof(*sessions[slot])); free(sessions[slot]); }
  s->id = next_id++; sessions[slot] = s;
  int64_t id = s->id;
  pthread_mutex_unlock(&registry_lock); *code = LSQ_OK; return id;
 }
 pthread_mutex_unlock(&registry_lock);
 /* Unpublished storage has never entered open: no QNN or process lease exists. */
 HtpaBackendResult unused;
 (void)htpa_backend_close(s->backend, &unused);
 (void)htpa_backend_destroy(s->backend);
 memset(s, 0, sizeof(*s)); free(s); *code = LSQ_STATE_REJECTED; return 0;
}
void htpa_open(int64_t id, int64_t mono, int64_t elapsed_ms, HtpaStart start, HtpaResult *out) {
 memset(out, 0, sizeof(*out));
 Call c = acquire(id, "open", 1, start);
 if (c.code != LSQ_OK) { finish(&c, out); return; }
 Session *s = c.s; uint64_t boot = 0;
 pthread_mutex_lock(&registry_lock);
 int eligible = s->phase == ALLOCATED && !s->closing && mono > 0 && elapsed_boot(elapsed_ms, &boot) &&
                clocks_current(s, boot, (uint64_t)mono);
 if (eligible) { s->phase = OPENING; s->open_boot = boot; s->open_mono = (uint64_t)mono; s->open_ms = elapsed_ms; }
 pthread_mutex_unlock(&registry_lock);
 if (!eligible) { retire_failure(&c, LSQ_RETIRED_OR_DEADLINE, "original_open_scope"); finish(&c, out); return; }
 int rc = htpa_backend_open(s->backend, s->native_dir, s->dsp_dir, boot, (uint64_t)mono, &c.backend);
 pthread_mutex_lock(&registry_lock);
 s->pins = c.backend.artifact_pins_verified;
 if (c.backend.raw_fresh && c.backend.raw.slot == 11) s->affine_positive += c.backend.raw.positive_3004_count;
 if (rc == LSQ_OK && clocks_current(s, boot, (uint64_t)mono)) { s->phase = OPEN; s->affine_completed++; }
 else if (rc == LSQ_OK) rc = LSQ_RETIRED_OR_DEADLINE;
 pthread_mutex_unlock(&registry_lock);
 if (rc != LSQ_OK) retire_failure(&c, rc, c.backend.stage[0] ? c.backend.stage : "open_return_scope");
 else { c.code = LSQ_OK; c.stage = "open_affine_ready"; }
 finish(&c, out);
}
void htpa_begin_event(int64_t id, int64_t mono, int64_t elapsed_ms, HtpaStart start, HtpaResult *out) {
 memset(out, 0, sizeof(*out));
 Call c = acquire(id, "begin_event", 1, start);
 if (c.code != LSQ_OK) { finish(&c, out); return; }
 Session *s = c.s; uint64_t boot = 0;
 pthread_mutex_lock(&registry_lock);
 int eligible = s->phase == OPEN && !s->closing && !s->active_event &&
                (s->event_sequence == 0 || s->next_slot == 11) && s->event_sequence < INT64_MAX &&
                mono > 0 && elapsed_boot(elapsed_ms, &boot) && clocks_current(s, boot, (uint64_t)mono);
 if (eligible) {
  s->event_sequence++; s->event_boot = boot; s->event_mono = (uint64_t)mono; s->event_ms = elapsed_ms;
  s->active_event = 1; s->next_slot = 0;
 }
 pthread_mutex_unlock(&registry_lock);
 if (!eligible) retire_failure(&c, LSQ_STATE_REJECTED, "event_scope_or_sequence");
 else { c.code = LSQ_OK; c.stage = "original_event_bound"; }
 finish(&c, out);
}
void htpa_dense(int64_t id, int weight_index, const double *input, unsigned count,
                 int64_t mono, HtpaStart start, HtpaResult *out) {
 memset(out, 0, sizeof(*out));
 Call c = acquire(id, "dense", 1, start); c.weight_index = weight_index;
 if (c.code != LSQ_OK) { finish(&c, out); return; }
 Session *s = c.s;
 int slot = weight_index >= 0 && weight_index <= 20 && weight_index % 2 == 0 ? weight_index / 2 : -1;
 c.slot = slot;
 unsigned expected_count = slot == 0 ? 32u : slot >= 1 && slot < 9 ? 64u : 71u;
 unsigned rows = slot >= 0 && slot < 9 ? 64u : 28u;
 int finite = input != NULL && count == expected_count && slot >= 0;
 if (finite) for (unsigned i = 0; i < count; i++) if (!isfinite(input[i]) || !isfinite((float)input[i])) { finite = 0; break; }
 pthread_mutex_lock(&registry_lock);
 uint64_t boot = s->event_boot, original_mono = s->event_mono;
 int eligible = finite && s->phase == OPEN && !s->closing && s->active_event && s->next_slot == slot &&
                mono > 0 && (uint64_t)mono == original_mono && clocks_current(s, boot, original_mono) &&
                s->dense_invocations < INT64_MAX && s->dense_accepted < INT64_MAX &&
                s->dense_events < INT64_MAX && s->positive_events <= INT64_MAX - 128 && s->hardware_receipts < INT64_MAX;
 if (eligible) s->dense_invocations++;
 pthread_mutex_unlock(&registry_lock);
 if (!eligible) { retire_failure(&c, finite ? LSQ_STATE_REJECTED : LSQ_ARGUMENT, "dense_original_scope_or_slot"); finish(&c, out); return; }
 int rc = htpa_backend_dense(s->backend, (unsigned)slot, input, count, out->values, rows, boot, original_mono, &c.backend);
 pthread_mutex_lock(&registry_lock);
 s->pins = c.backend.artifact_pins_verified;
 if (c.backend.raw_fresh) {
  if (c.backend.raw.hardware_execute_observed) s->hardware_receipts++;
  s->positive_events += c.backend.raw.positive_3004_count;
 }
 if (rc == LSQ_OK) {
  for (unsigned i = 0; i < rows; i++) if (!isfinite(out->values[i]) || out->values[i] != (double)(float)out->values[i]) { rc = LSQ_NONFINITE; break; }
 }
 if (rc == LSQ_OK && (!clocks_current(s, boot, original_mono) || !s->active_event || s->next_slot != slot)) rc = LSQ_RETIRED_OR_DEADLINE;
 if (rc == LSQ_OK) {
  out->output_elements = rows; s->dense_accepted++; s->next_slot++;
  if (slot == 10) { s->active_event = 0; s->dense_events++; }
 }
 pthread_mutex_unlock(&registry_lock);
 if (rc != LSQ_OK) retire_failure(&c, rc, c.backend.stage[0] ? c.backend.stage : "dense_return_scope");
 else { c.code = LSQ_OK; c.stage = "dense_admitted"; }
 finish(&c, out);
}
void htpa_retire(int64_t id, HtpaStart start, HtpaResult *out) {
 memset(out, 0, sizeof(*out));
 Call c = acquire(id, "retire", 0, start);
 if (c.code != LSQ_OK) { finish(&c, out); return; }
 pthread_mutex_lock(&registry_lock);
 atomic_store_explicit(&c.s->retired, 1, memory_order_release);
 c.s->active_event = 0;
 HtpaBackend *backend = c.s->backend;
 pthread_mutex_unlock(&registry_lock);
 /* The borrow pins backend/control storage until this call finishes. */
 htpa_backend_retire(backend);
 c.code = LSQ_OK; c.stage = "retirement_established";
 finish(&c, out);
}
void htpa_close(int64_t id, HtpaStart start, HtpaResult *out) {
 memset(out, 0, sizeof(*out));
 Call c = acquire(id, "close", 1, start);
 if (c.code != LSQ_OK) { finish(&c, out); return; }
 Session *s = c.s;
 pthread_mutex_lock(&registry_lock);
 if (s->phase == CLOSED) {
  c.code = s->cleanup_known ? LSQ_OK : LSQ_CLEANUP_PENDING;
  c.stage = "retained_closed_receipt";
  pthread_mutex_unlock(&registry_lock); finish(&c, out); return;
 }
 /* Close the gate before checking existing borrowers. Late rejected calls read
  * only metadata and cannot touch backend/control storage. */
 s->closing = 1; s->phase = CLOSING; s->active_event = 0;
 atomic_store_explicit(&s->retired, 1, memory_order_release);
 int drained = s->references == 1;
 HtpaBackend *backend = s->backend;
 pthread_mutex_unlock(&registry_lock);
 htpa_backend_retire(backend);
 if (!drained) { c.code = LSQ_CLEANUP_PENDING; c.stage = "registry_borrowers_pending"; finish(&c, out); return; }
 int rc = htpa_backend_close(backend, &c.backend);
 if (rc == LSQ_OK && c.backend.cleanup_known) rc = htpa_backend_destroy(backend);
 else if (rc == LSQ_OK) rc = LSQ_CLEANUP_PENDING;
 pthread_mutex_lock(&registry_lock);
 s->cleanup = c.backend;
 if (rc == LSQ_OK) { s->backend = NULL; s->cleanup_known = 1; s->phase = CLOSED; }
 pthread_mutex_unlock(&registry_lock);
 c.code = rc; c.stage = rc == LSQ_OK ? "owned_cleanup_completed" : "owned_cleanup_pending";
 finish(&c, out);
}
