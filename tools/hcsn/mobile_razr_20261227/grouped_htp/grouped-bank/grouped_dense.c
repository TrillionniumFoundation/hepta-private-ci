/* HOST-qualified scheduling/packing candidate; no QNN runtime or CPU fallback.
 * A production caller must supply a separately qualified accelerator execute
 * callback and event/owner admission. This is not linked into frozen 027. */
#include "grouped_dense.h"
#include <math.h>
#include <string.h>

const HgShape hg_shapes[HG_GROUPS] = {
  {0, 1, 64, 32}, {1, 3, 64, 64}, {4, 1, 64, 64},
  {5, 3, 64, 64}, {8, 1, 64, 64}, {9, 2, 28, 71}
};

static int fail(HgOwner *o, int code) {
  if (o) { o->retired = 1; o->active = 0; }
  return code;
}

int hg_pack(HgOwner *o, HgExecute execute, HgCurrent current, void *opaque) {
  if (!o || !execute || !current) return LSQ_ARGUMENT;
  memset(o, 0, sizeof(*o));
  o->execute = execute; o->current = current; o->opaque = opaque;
  for (unsigned g = 0; g < HG_GROUPS; g++) {
    const HgShape *s = &hg_shapes[g]; HgPacked *p = &o->group[g];
    p->rows = s->slices * s->rows_per_slice; p->cols = s->cols;
    for (unsigned i = 0; i < s->slices; i++) {
      const float *w, *b; unsigned rows, cols;
      if (lsq_parameter(s->first_slot + i, &w, &b, &rows, &cols) ||
          rows != s->rows_per_slice || cols != s->cols) return fail(o, LSQ_IDENTITY);
      for (unsigned j = 0; j < rows * cols; j++) if (!isfinite(w[j])) return fail(o, LSQ_NONFINITE);
      for (unsigned j = 0; j < rows; j++) if (!isfinite(b[j])) return fail(o, LSQ_NONFINITE);
      memcpy(p->weight + i * rows * cols, w, sizeof(float) * rows * cols);
      memcpy(p->bias + i * rows, b, sizeof(float) * rows);
    }
  }
  return LSQ_OK;
}

int hg_begin(HgOwner *o, uint64_t event, uint64_t deadline) {
  if (!o || !o->execute || !o->current || o->retired || o->active ||
      !event || event <= o->event_id || !deadline) return fail(o, LSQ_ARGUMENT);
  if (!o->current(o->opaque, deadline)) return fail(o, LSQ_RETIRED_OR_DEADLINE);
  o->event_id = event; o->original_deadline = deadline;
  o->next_slot = o->next_group = o->logical_slices = o->physical_groups = 0;
  o->active = 1;
  memset(o->source_input, 0, sizeof(o->source_input));
  for (unsigned j = 0; j < HG_MAX_ROWS; j++) o->output[j] = NAN;
  return LSQ_OK;
}

int hg_dense(void *opaque, unsigned slot, const double *x, unsigned cols,
             double *y, unsigned rows, uint64_t deadline) {
  HgOwner *o = opaque;
  if (!o || !x || !y || o->retired || !o->active || slot != o->next_slot ||
      slot >= 11 || deadline != o->original_deadline) return fail(o, LSQ_ARGUMENT);
  if (!o->current(o->opaque, deadline)) return fail(o, LSQ_RETIRED_OR_DEADLINE);
  unsigned g = 0;
  while (g + 1 < HG_GROUPS && hg_shapes[g + 1].first_slot <= slot) g++;
  const HgShape *s = &hg_shapes[g];
  if (cols != s->cols || rows != s->rows_per_slice ||
      slot >= s->first_slot + s->slices) return fail(o, LSQ_ARGUMENT);
  for (unsigned j = 0; j < cols; j++)
    if (!isfinite(x[j]) || !isfinite((float)x[j])) return fail(o, LSQ_NONFINITE);
  if (slot == s->first_slot) {
    if (g != o->next_group) return fail(o, LSQ_STATE_REJECTED);
    float input[HG_MAX_COLS];
    memcpy(o->source_input, x, sizeof(double) * cols);
    for (unsigned j = 0; j < cols; j++) input[j] = (float)x[j];
    for (unsigned j = 0; j < o->group[g].rows; j++) o->output[j] = NAN;
    int rc = o->execute(o->opaque, g, &o->group[g], input, o->output, deadline);
    o->physical_groups++;
    if (rc) return fail(o, rc);
    if (!o->current(o->opaque, deadline)) return fail(o, LSQ_RETIRED_OR_DEADLINE);
    for (unsigned j = 0; j < o->group[g].rows; j++)
      if (!isfinite(o->output[j])) return fail(o, LSQ_NONFINITE);
    o->next_group++;
  } else if (g + 1 != o->next_group ||
             memcmp(o->source_input, x, sizeof(double) * cols)) {
    return fail(o, LSQ_IDENTITY);
  }
  /* A slice of one physical result retains the same group identity.
   * No profile is duplicated and no new accelerator execution is claimed. */
  const unsigned offset = (slot - s->first_slot) * rows;
  for (unsigned j = 0; j < rows; j++) y[j] = (double)o->output[offset + j];
  o->logical_slices++; o->next_slot++;
  return LSQ_OK;
}

int hg_finish(HgOwner *o) {
  if (!o || o->retired || !o->active || o->next_slot != 11 ||
      o->next_group != HG_GROUPS || o->logical_slices != 11 ||
      o->physical_groups != HG_GROUPS) return fail(o, LSQ_STATE_REJECTED);
  if (!o->current(o->opaque, o->original_deadline)) return fail(o, LSQ_RETIRED_OR_DEADLINE);
  o->active = 0; return LSQ_OK;
}

void hg_retire(HgOwner *o) { if (o) { o->retired = 1; o->active = 0; } }
