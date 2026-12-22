#include <math.h>
#include <stddef.h>
/* Last dimension in coeff is contiguous [constant,linear,quadratic,cubic]. */
void hermite_apply(const double *restrict a, const double *restrict coeff,
                   size_t count, size_t intervals, double *restrict out) {
    for (size_t i=0; i<count; ++i) {
        const double r = exp(-fabs(a[i]));
        const double q = a[i] >= 0.0 ? 1.0/(1.0+r) : r/(1.0+r);
        const double t = q * (double)intervals;
        const size_t j = t < (double)intervals ? (size_t)t : intervals-1;
        const double v = t - (double)j;
        const double *p = coeff + 4*j;
        out[i] = p[0]+v*(p[1]+v*(p[2]+v*p[3]));
    }
}
