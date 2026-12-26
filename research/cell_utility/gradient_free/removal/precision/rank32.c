#include <math.h>
#include <stddef.h>

/* Single-row deletion in float32. Work on copies only. Return zero on success. */
size_t delete_row(float *restrict upper, float *restrict x, size_t d) {
    for (size_t k=0; k<d; ++k) {
        float *r = upper + k*d;
        const float a = r[k], b = x[k];
        if (!(a > fabsf(b)) || !isfinite(a)) return k+1;
        if (b == 0.f) continue;
        const float h = sqrtf((a-fabsf(b)) * (a+fabsf(b)));
        if (!(h > 0.f) || !isfinite(h)) return k+1;
        const float c = a/h, s = b/h;
        r[k] = h;
        for (size_t j=k+1; j<d; ++j) {
            const float p = r[j], q = x[j];
            r[j] = c*p - s*q;
            x[j] = c*q - s*p;
        }
    }
    return 0;
}
