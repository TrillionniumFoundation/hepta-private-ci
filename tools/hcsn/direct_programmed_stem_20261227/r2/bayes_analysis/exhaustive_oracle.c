#include <stdint.h>
#include <stddef.h>

typedef uint64_t (*kernel_fn)(uint64_t, uint64_t, uint64_t);
typedef __uint128_t wide;
static const uint64_t scale = UINT64_C(1) << 24;

uint64_t zero_output(uint64_t r, uint64_t a, uint64_t o) {
    (void)r; (void)a; (void)o;
    return 0;
}

/* Exact positive rational rounding, evaluated with independent 128-bit
 * intermediates. Output: count, mismatches, first r, expected, actual, sum. */
int verify_batch(kernel_fn function, const uint64_t weights[16],
                 uint64_t begin, uint64_t end, uint64_t action,
                 uint64_t observation, uint64_t output[6]) {
    if (!function || !weights || !output || begin > end ||
        end > scale + 1 || action > 1 || observation > 1) return 2;
    for (size_t j = 0; j < 6; ++j) output[j] = 0;
    const uint64_t *w = weights + 4 * (2 * action + observation);
    for (size_t j = 0; j < 4; ++j) if (w[j] > scale) return 3;
    for (uint64_t r = begin; r < end; ++r) {
        wide left = (wide)(scale-r)*w[0] + (wide)r*w[2];
        wide right = (wide)(scale-r)*w[1] + (wide)r*w[3];
        wide j0 = (2*left + scale)/(2*scale);
        wide j1 = (2*right + scale)/(2*scale);
        wide den = j0+j1;
        if (!den) return 4;
        uint64_t expected = (uint64_t)((2*j1*scale+den)/(2*den));
        uint64_t actual = function(r,action,observation);
        ++output[0]; output[5] += actual;
        if (actual != expected) {
            if (!output[1]) {output[2]=r;output[3]=expected;output[4]=actual;}
            ++output[1];
        }
    }
    return 0;
}
