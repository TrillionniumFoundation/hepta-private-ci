/* Batch caller for the direct HIA kernel. The C baseline uses the same tables. */
#include <math.h>
#include <stdint.h>
#include <stddef.h>

extern uint64_t strip_q30(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
static const uint64_t S = UINT64_C(1) << 30;

int apply(const double *x, size_t count, const double *ctrl, const uint64_t *q,
          int use_hia, double *out) {
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(x[i]) || x[i] > 1.) return 1;
        double pos = x[i] > 0 ? x[i] * 256. : 0.;
        size_t k = pos >= 256. ? 255 : (size_t)pos;
        double t = pos - k;
        for (size_t j = 0; j < 2; ++j) {
            size_t offset = k * 8 + j;
            if (use_hia) {
                const uint64_t *a = q + offset;
                out[2*i+j] = strip_q30(a[0], a[2], a[4], a[6], (uint64_t)(S*t+.5))/(double)S;
            } else {
                const double *a = ctrl + offset;
                double z = 1.-t;
                out[2*i+j] = z*z*z*a[0] + 3.*t*z*(z*a[2]+t*a[4]) + t*t*t*a[6];
            }
        }
    }
    return 0;
}
