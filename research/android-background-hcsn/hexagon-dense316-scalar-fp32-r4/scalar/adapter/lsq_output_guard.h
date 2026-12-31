#ifndef HEPTA_LEASED_QNN_OUTPUT_GUARD_H
#define HEPTA_LEASED_QNN_OUTPUT_GUARD_H
int lsq_output_sentinel(void *buffer,unsigned rows,unsigned tensor_bits);
/* On incomplete/nonfinite data, proposed stays untouched; finite_count reports observed payload. */
int lsq_output_finite(const void *buffer,unsigned rows,unsigned tensor_bits,double *proposed,unsigned *finite_count);
#endif
