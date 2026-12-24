#include <math.h>
#include <stdint.h>
#include <stddef.h>

extern uint64_t strip_pair(uint64_t, uint64_t, uint64_t);

/* 8192 intervals, Q20 values, Q10 interpolation coordinate, two 32-bit lanes. */
int apply_pair(const double *x, size_t n, const uint64_t *table, int hia, double *out) {
    for (size_t i = 0; i < n; ++i) {
        if (!isfinite(x[i]) || x[i] > 1.) return 1;
        double pos = x[i] > 0 ? x[i]*8192. : 0.;
        size_t k = pos >= 8192. ? 8191 : (size_t)pos;
        uint64_t u = (uint64_t)((pos-k)*1024.+.5);
        uint64_t a = table[k], b = table[k+1];
        uint64_t z = hia ? strip_pair(a,b,u) : a*(1024-u)+b*u;
        out[2*i] = (double)(z >> 32)*0x1p-30;
        out[2*i+1] = (double)(z & UINT32_MAX)*0x1p-30;
    }
    return 0;
}
