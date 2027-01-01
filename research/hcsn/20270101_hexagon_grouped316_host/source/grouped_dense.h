#ifndef HEPTA_GROUPED_DENSE_CANDIDATE_H
#define HEPTA_GROUPED_DENSE_CANDIDATE_H
#include <stdint.h>
#include "lsq_model.h"

/* Independent proposal: these are physical groups, never eleven fake profiles. */
#define HG_GROUPS 6
#define HG_MAX_ROWS 192
#define HG_MAX_COLS 71
#define HG_MAX_COEFFICIENTS (192 * 64)
typedef struct {
  unsigned first_slot, slices, rows_per_slice, cols;
} HgShape;
extern const HgShape hg_shapes[HG_GROUPS];
typedef struct {
  float weight[HG_MAX_COEFFICIENTS], bias[HG_MAX_ROWS];
  unsigned rows, cols;
} HgPacked;
typedef int (*HgExecute)(void *, unsigned, const HgPacked *, const float *, float *, uint64_t);
typedef int (*HgCurrent)(void *, uint64_t);
typedef struct {
  HgPacked group[HG_GROUPS];
  HgExecute execute;
  HgCurrent current;
  void *opaque;
  uint64_t event_id, original_deadline;
  unsigned next_slot, next_group, logical_slices, physical_groups;
  int active, retired;
  double source_input[HG_MAX_COLS];
  float output[HG_MAX_ROWS];
} HgOwner;

int hg_pack(HgOwner *, HgExecute, HgCurrent, void *);
int hg_begin(HgOwner *, uint64_t event_id, uint64_t original_deadline);
int hg_dense(void *, unsigned slot, const double *, unsigned cols,
             double *, unsigned rows, uint64_t original_deadline);
int hg_finish(HgOwner *);
void hg_retire(HgOwner *);
#endif
