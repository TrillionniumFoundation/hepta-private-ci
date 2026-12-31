#include "source-r5/lsq_half.h"
#include <stddef.h>
void audit_to_half(const float *x, uint16_t *out, size_t n) {
  for (size_t i=0; i<n; ++i) out[i] = lsq_float_to_half(x[i]);
}
void audit_from_half(const uint16_t *x, float *out, size_t n) {
  for (size_t i=0; i<n; ++i) out[i] = lsq_half_to_float(x[i]);
}
