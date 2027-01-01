/* Executable HOST numerical comparison. No QNN libraries, phone or effects.
 * Original lsq_step and pinned original parameters are linked unchanged. */
#define _GNU_SOURCE
#include "grouped_dense.h"
#include "probe_reference.h"
#include <fenv.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>
#include <limits.h>

enum {STRICT_F32, HALF_WEIGHTS, HALF_IO_OPTIMISTIC, Q16_OPTIMISTIC, HALF_OUTPUT_GRID, MODES};
static const char *names[MODES] = {
  "GROUPED_F32_SAME_ROW_ORDER", "F16_WEIGHT_STORAGE_F32_MATH",
  "F16_INPUT_WEIGHT_BIAS_AND_OUTPUT_F32_ACCUMULATION_HYPOTHESIS",
  "STATIC_A16W16_INT64_ACCUMULATION_F32_OUTPUT_HYPOTHESIS",
  "F16_OUTPUT_GRID_ONLY_F32_INPUT_WEIGHT_MATH"
};
typedef struct {
  uint64_t count, violations, bit_mismatches;
  double max_abs, max_tolerance_fraction;
} Stat;
typedef struct {
  uint64_t checks, violations, input_bound_refusals, accumulator_exceeds_int32;
  double max_abs, max_fraction;
} DenseStat;
typedef struct {
  unsigned mode, event;
  uint64_t deadline, physical_calls, logical_calls;
  double activation_bound[HG_GROUPS], weight_scale[HG_GROUPS];
  DenseStat dense;
  int live, late, inject_nan;
} Host;
static const char *core = "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef";
static const uint64_t deadline_value = UINT64_C(600000000000);
static unsigned assertions, assertion_failures;

static float half(float x) { return (float)(_Float16)x; }
static int current(void *v, uint64_t d) { Host *h = v; return h->live && !h->late && d == h->deadline; }
static int owner_current(void *v, uint64_t d) { HgOwner *o = v; return !o->retired && o->current(o->opaque, d); }
static float scalar_row(const float *w, const float *x, unsigned n, float b) {
  float sum = 0.0f;
  for (unsigned j = 0; j < n; j++) { float p = w[j] * x[j]; sum = sum + p; }
  return sum + b;
}
static void stat_add(Stat *s, double x, double ref) {
  double error = fabs(x - ref), tol = 3e-5 + 3e-5 * fabs(ref);
  s->count++; s->violations += !isfinite(x) || error > tol;
  s->bit_mismatches += memcmp(&x, &ref, sizeof(double)) != 0;
  if (error > s->max_abs) s->max_abs = error;
  if (error / tol > s->max_tolerance_fraction) s->max_tolerance_fraction = error / tol;
}
static void compare(Stat *s, const LsqResult *x, const LsqResult *ref) {
  for (unsigned j = 0; j < 316; j++) stat_add(s, x->state.values[j], ref->state.values[j]);
  for (unsigned j = 0; j < 71; j++) stat_add(s, x->features[j], ref->features[j]);
  for (unsigned j = 0; j < 28; j++) { stat_add(s, x->original_output[j], ref->original_output[j]); stat_add(s, x->phone_output[j], ref->phone_output[j]); }
}
static void oracle_compare(Stat *s, const LsqResult *x, const LpqEvent *ref) {
  for (unsigned j = 0; j < 316; j++) stat_add(s, x->state.values[j], ref->state[j]);
  for (unsigned j = 0; j < 71; j++) stat_add(s, x->features[j], ref->features[j]);
  for (unsigned j = 0; j < 28; j++) { stat_add(s, x->original_output[j], ref->original[j]); stat_add(s, x->phone_output[j], ref->phone[j]); }
}
static unsigned argmax(const double *x) { unsigned best = 0; for (unsigned i = 1; i < 28; i++) if (x[i] > x[best]) best = i; return best; }
static int counters_equal(const LsqResult *a, const LsqResult *b) {
  return a->state.cursor == b->state.cursor && a->state.receipt == b->state.receipt &&
    a->state.receipt_cursor == b->state.receipt_cursor && a->state.physical_time == b->state.physical_time;
}
static int execute(void *v, unsigned g, const HgPacked *p, const float *x, float *out, uint64_t d) {
  Host *h = v;
  if (!current(h, d) || g >= HG_GROUPS) return LSQ_RETIRED_OR_DEADLINE;
  h->physical_calls++;
  for (unsigned row = 0; row < p->rows; row++) {
    const float *w = p->weight + row * p->cols;
    const float ref = scalar_row(w, x, p->cols, p->bias[row]);
    float observed = ref;
    if (h->mode == HALF_WEIGHTS || h->mode == HALF_IO_OPTIMISTIC) {
      float sum = 0.0f;
      for (unsigned col = 0; col < p->cols; col++) {
        float a = h->mode == HALF_IO_OPTIMISTIC ? half(x[col]) : x[col];
        float product = half(w[col]) * a; sum = sum + product;
      }
      float b = h->mode == HALF_IO_OPTIMISTIC ? half(p->bias[row]) : p->bias[row];
      observed = sum + b;
      if (h->mode == HALF_IO_OPTIMISTIC) observed = half(observed);
    } else if (h->mode == Q16_OPTIMISTIC) {
      const double sx = h->activation_bound[g] / 32767.0, sw = h->weight_scale[g];
      int64_t acc = 0;
      for (unsigned col = 0; col < p->cols; col++) {
        if (fabs(x[col]) > h->activation_bound[g]) { h->dense.input_bound_refusals++; return LSQ_ARGUMENT; }
        int64_t a = (int64_t)nearbyint((double)x[col] / sx);
        int64_t b = (int64_t)nearbyint((double)w[col] / sw);
        if (a < -32767 || a > 32767 || b < -32767 || b > 32767) return LSQ_ARGUMENT;
        acc += a * b;
      }
      h->dense.accumulator_exceeds_int32 += acc < INT32_MIN || acc > INT32_MAX;
      observed = (float)((double)acc * sx * sw + (double)p->bias[row]);
    } else if (h->mode == HALF_OUTPUT_GRID) observed = half(ref);
    const double error = fabs((double)observed - ref), tol = 3e-5 + 3e-5 * fabs(ref);
    h->dense.checks++; h->dense.violations += !isfinite(observed) || error > tol;
    if (error > h->dense.max_abs) h->dense.max_abs = error;
    if (error / tol > h->dense.max_fraction) h->dense.max_fraction = error / tol;
    out[row] = observed;
  }
  if (h->inject_nan) out[0] = NAN;
  return LSQ_OK;
}

static uint64_t grid_checks, grid_violations;
static double grid_max_fraction, grid_ref, grid_nearest, grid_error, grid_tolerance;
static unsigned grid_event, grid_slot, grid_row;
static int original(void *v, unsigned slot, const double *x, unsigned n, double *out, unsigned rows, uint64_t d) {
  Host *h = v; const float *w, *b; unsigned nr, nc;
  if (!current(h, d) || slot != h->logical_calls % 11 || lsq_parameter(slot, &w, &b, &nr, &nc) || nr != rows || nc != n) return LSQ_ARGUMENT;
  h->logical_calls++;
  float input[HG_MAX_COLS]; for (unsigned i = 0; i < n; i++) input[i] = (float)x[i];
  for (unsigned row = 0; row < rows; row++) {
    const float a = scalar_row(w + row * n, input, n, b[row]); out[row] = (double)a;
    const double nearest = half(a), error = fabs((double)a - nearest), tol = 3e-5 + 3e-5 * fabs(a);
    grid_checks++; grid_violations += error > tol;
    if (error / tol > grid_max_fraction) {
      grid_max_fraction = error / tol; grid_ref = a; grid_nearest = nearest; grid_error = error; grid_tolerance = tol;
      grid_event = h->event; grid_slot = slot; grid_row = row;
    }
  }
  return LSQ_OK;
}
static int setup(HgOwner *o, Host *h, unsigned mode) {
  memset(h, 0, sizeof(*h)); h->mode = mode; h->deadline = deadline_value; h->live = 1;
  int rc = hg_pack(o, execute, current, h); if (rc) return rc;
  const float *w0, *b0, *w4, *b4, *w8, *b8; unsigned rows, cols;
  if (lsq_parameter(0,&w0,&b0,&rows,&cols) || lsq_parameter(4,&w4,&b4,&rows,&cols) || lsq_parameter(8,&w8,&b8,&rows,&cols)) return 1;
  double head_bound = 1;
  for (unsigned r = 0; r < 64; r++) {
    double b = fabs(b0[r]) + fabs(lsq_config[5]) * (fabs(b4[r]) + fabs(b8[r]));
    for (unsigned j = 0; j < 32; j++) b += fabs(w0[r*32+j]);
    for (unsigned j = 0; j < 64; j++) b += fabs(lsq_config[5]) * 3.750001 * (fabs(w4[r*64+j]) + fabs(w8[r*64+j]));
    if (2 * (1 + b) > head_bound) head_bound = 2 * (1 + b);
  }
  double bounds[HG_GROUPS] = {1, 8.000001, 3.750001, 8.000001, 3.750001, head_bound};
  for (unsigned g = 0; g < HG_GROUPS; g++) {
    h->activation_bound[g] = bounds[g]; double bound = 0;
    for (unsigned j = 0; j < o->group[g].rows * o->group[g].cols; j++) if (fabs(o->group[g].weight[j]) > bound) bound = fabs(o->group[g].weight[j]);
    h->weight_scale[g] = (bound ? bound : 1) / 32767.0;
  }
  return 0;
}
static void check(int predicate) { assertions++; if (!predicate) assertion_failures++; }
static void refusal_checks(void) {
  HgOwner *o = calloc(1, sizeof(*o)); Host h; double x[71] = {0}, y[64];
  check(o && !setup(o,&h,0)); check(!hg_begin(o,1,deadline_value));
  check(hg_dense(o,1,x,64,y,64,deadline_value) != 0 && h.physical_calls == 0);
  check(!setup(o,&h,0)); check(!hg_begin(o,1,deadline_value)); check(!hg_dense(o,0,x,32,y,64,deadline_value));
  check(!hg_dense(o,1,x,64,y,64,deadline_value)); x[0] = 1;
  check(hg_dense(o,2,x,64,y,64,deadline_value) == LSQ_IDENTITY && h.physical_calls == 2); x[0] = 0;
  check(!setup(o,&h,0)); check(!hg_begin(o,1,deadline_value));
  check(hg_dense(o,0,x,32,y,64,deadline_value+1) != 0 && h.physical_calls == 0);
  check(!setup(o,&h,0)); check(!hg_begin(o,1,deadline_value)); h.inject_nan = 1;
  check(hg_dense(o,0,x,32,y,64,deadline_value) == LSQ_NONFINITE);
  check(!setup(o,&h,0)); check(!hg_begin(o,1,deadline_value)); h.late = 1;
  check(hg_dense(o,0,x,32,y,64,deadline_value) == LSQ_RETIRED_OR_DEADLINE && h.physical_calls == 0);
  check(!setup(o,&h,0)); check(!hg_begin(o,1,deadline_value));
  check(hg_finish(o) == LSQ_STATE_REJECTED); check(hg_begin(o,2,deadline_value) != 0);
  free(o);
}
static void print_stat(const Stat *s) {
  printf("{\"compared\":%"PRIu64",\"violations\":%"PRIu64",\"bit_mismatches\":%"PRIu64",\"max_abs\":%.17g,\"max_tolerance_fraction\":%.17g}",s->count,s->violations,s->bit_mismatches,s->max_abs,s->max_tolerance_fraction);
}
int main(int argc, char **argv) {
  if (argc != 3 || fesetround(FE_TONEAREST)) return 64;
  LpqReference fixture; lpq_reference_init(&fixture);
  if (!lpq_reference_open(&fixture,argv[1],argv[2])) return 65;
  HgOwner *owners[MODES]; Host host[MODES], baseline; memset(&baseline,0,sizeof(baseline));
  baseline.deadline = deadline_value; baseline.live = 1;
  for (unsigned m=0;m<MODES;m++) { owners[m]=calloc(1,sizeof(HgOwner)); if (!owners[m] || setup(owners[m],&host[m],m)) return 66; }
  Stat stats[MODES] = {0}, oracle[MODES] = {0}, original_oracle = {0};
  uint64_t exact_mismatches[MODES] = {0}, head_argmax_mismatches[MODES] = {0}, logical[MODES] = {0};
  unsigned events = 0;
  for (unsigned c=0;c<6;c++) {
    LsqState refstate, state[MODES]; if (lsq_initial(core,LSQ_HOST_F32_REFERENCE,&refstate)) return 67;
    for (unsigned m=0;m<MODES;m++) if (lsq_initial(core,LSQ_HOST_F32_REFERENCE,&state[m])) return 68;
    for (unsigned e=0;e<fixture.counts[c];e++) {
      LpqEvent input; LsqResult ref;
      if (!lpq_reference_event(&fixture,c,e,&input)) return 69;
      baseline.event=events; LsqKernel rk={&baseline,core,LSQ_HOST_F32_REFERENCE,current,original};
      if (lsq_step(&rk,input.input,&refstate,input.elapsed,deadline_value,&ref)) return 70;
      oracle_compare(&original_oracle,&ref,&input); refstate=ref.state;
      for (unsigned m=0;m<MODES;m++) {
        LsqResult out; host[m].event=events;
        if (hg_begin(owners[m],events+1,deadline_value)) return 71;
        LsqKernel ck={owners[m],core,LSQ_HOST_F32_REFERENCE,owner_current,hg_dense};
        if (lsq_step(&ck,input.input,&state[m],input.elapsed,deadline_value,&out)) return 72;
        if (hg_finish(owners[m])) return 73;
        logical[m]+=out.dense_calls; compare(&stats[m],&out,&ref); oracle_compare(&oracle[m],&out,&input);
        exact_mismatches[m]+=!counters_equal(&out,&ref);
        head_argmax_mismatches[m]+=argmax(out.phone_output)!=argmax(ref.phone_output);
        state[m]=out.state;
      }
      events++;
    }
  }
  refusal_checks();
  int unchanged=lpq_reference_unchanged(&fixture); lpq_reference_close(&fixture);
  int pass=events==1344 && !original_oracle.violations && stats[0].count==595392 && !stats[0].bit_mismatches &&
    !exact_mismatches[0] && host[0].physical_calls==8064 && logical[0]==14784 && !assertion_failures && unchanged;
  printf("{\"schema\":\"hepta.grouped316.host-comparison.v1\",\"host_only\":true,\"original_model_function_unchanged\":true,\"qnn_runtime_calls\":0,\"phone_operations\":0,\"atol\":3e-5,\"rtol\":3e-5,\"events\":%u,\"grouping_qualification_passed\":%s,\"fixtures_unchanged\":%s,\"refusal_assertions\":%u,\"refusal_assertion_failures\":%u,\"original_reference_vs_fixed_oracle\":",events,pass?"true":"false",unchanged?"true":"false",assertions,assertion_failures);
  print_stat(&original_oracle);
  printf(",\"binary16_output_grid_lower_bound\":{\"checked_dense_values\":%"PRIu64",\"values_with_no_representable_half_inside_original_tolerance\":%"PRIu64",\"worst\":{\"global_event\":%u,\"slot\":%u,\"row\":%u,\"reference\":%.17g,\"nearest_half\":%.17g,\"minimum_absolute_error\":%.17g,\"tolerance\":%.17g,\"tolerance_fraction\":%.17g}},\"modes\":[",grid_checks,grid_violations,grid_event,grid_slot,grid_row,grid_ref,grid_nearest,grid_error,grid_tolerance,grid_max_fraction);
  for (unsigned m=0;m<MODES;m++) {
    if (m) printf(",");
    printf("{\"mode\":\"%s\",\"physical_group_callbacks\":%"PRIu64",\"logical_dense_slices\":%"PRIu64",\"causal_trajectory_vs_strict_f32\":",names[m],host[m].physical_calls,logical[m]); print_stat(&stats[m]);
    printf(",\"causal_trajectory_vs_fixed_oracle\":"); print_stat(&oracle[m]);
    printf(",\"exact_cursor_clock_receipt_mismatches\":%"PRIu64",\"phone_head_argmax_mismatches\":%"PRIu64",\"same_input_dense\":{\"compared\":%"PRIu64",\"violations\":%"PRIu64",\"max_abs\":%.17g,\"max_tolerance_fraction\":%.17g,\"input_bound_refusals\":%"PRIu64",\"int64_accumulators_exceeding_int32\":%"PRIu64"},\"activation_bounds\":[",exact_mismatches[m],head_argmax_mismatches[m],host[m].dense.checks,host[m].dense.violations,host[m].dense.max_abs,host[m].dense.max_fraction,host[m].dense.input_bound_refusals,host[m].dense.accumulator_exceeds_int32);
    for(unsigned g=0;g<HG_GROUPS;g++)printf("%s%.17g",g?",":"",host[m].activation_bound[g]);
    printf("],\"runtime_adoption_allowed\":false}");free(owners[m]);
  }
  printf("],\"hmx_utilization_observed\":false,\"speedup_measured\":false,\"general_foundation_qualification\":false}\n");
  return pass?0:1;
}
