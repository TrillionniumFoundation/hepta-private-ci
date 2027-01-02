/* Bounded 77-term readout: kernel arithmetic is IEEE binary32.
 * Two-word profile stores each coefficient/input in two binary32 words.
 * It is not a one-word FP32 checkpoint or an FP32 port of the HCSN core. */
#include <stddef.h>
#include <float.h>
#include <fenv.h>
#include <math.h>

enum { SINGLE_WORD = 1, TWO_WORD = 2 };
typedef struct { float hi, lo; } pair32;

static pair32 two_sum(float a, float b) {
    float s = a + b;
    float z = s - a;
    float e = (a - (s - z)) + (b - z);
    return (pair32){s, e};
}
static pair32 two_product(float a, float b) {
    float p = a * b;
    float ca = 4097.0f * a, cb = 4097.0f * b;
    float ah = ca - (ca - a), al = a - ah;
    float bh = cb - (cb - b), bl = b - bh;
    float e = ((ah * bh - p) + ah * bl) + al * bh;
    e = e + al * bl;
    return (pair32){p, e};
}
static pair32 add_pair(pair32 a, pair32 b) {
    pair32 s = two_sum(a.hi, b.hi);
    float t = a.lo + b.lo;
    return two_sum(s.hi, s.lo + t);
}
static pair32 multiply_pair(pair32 a, pair32 b) {
    pair32 p = two_product(a.hi, b.hi);
    p = add_pair(p, two_product(a.hi, b.lo));
    p = add_pair(p, two_product(a.lo, b.hi));
    return add_pair(p, two_product(a.lo, b.lo));
}
static int valid_word_pair(float hi, float lo, float limit) {
    return isfinite(hi) && isfinite(lo) && fabsf(hi) <= limit
        && fabsf(lo) <= 0x1p-23f * fabsf(hi) + 0x1p-126f;
}
int q77_environment(void) {
    volatile float small = 0x1p-140f, one = 1.0f;
    return sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24
        && FLT_MAX_EXP == 128 && fegetround() == FE_TONEAREST
        && small * one != 0.0f;
}
/* Caller supplies correctly sized arrays. Admission checks precede writes.
 * 0 success; 1 shape/profile; 2 value domain; 3 arithmetic environment. */
int q77_predict(size_t rows, const float *hhi, const float *hlo,
                const float *whi, const float *wlo, int profile, float *out) {
    if (!rows || rows > 50000 || !hhi || !hlo || !whi || !wlo || !out
        || (profile != SINGLE_WORD && profile != TWO_WORD)) return 1;
    if (!q77_environment()) return 3;
    for (size_t k = 0; k < 77; ++k)
        if (!valid_word_pair(whi[k], wlo[k], 0x1p20f)) return 2;
    for (size_t k = 0; k < rows * 11; ++k)
        if (!valid_word_pair(hhi[k], hlo[k], 16.0f)) return 2;
    for (size_t row = 0; row < rows; ++row) {
        pair32 h[11], phi[77];
        for (size_t i = 0; i < 11; ++i) {
            h[i] = (pair32){hhi[row * 11 + i], hlo[row * 11 + i]};
            phi[i] = h[i];
        }
        size_t k = 11;
        for (size_t i = 0; i < 11; ++i)
            for (size_t j = i; j < 11; ++j) {
                if (profile == SINGLE_WORD)
                    phi[k++] = (pair32){h[i].hi * h[j].hi, 0.0f};
                else phi[k++] = multiply_pair(h[i], h[j]);
            }
        if (profile == SINGLE_WORD) {
            float sum = 0.0f;
            for (k = 0; k < 77; ++k) {
                float product = whi[k] * phi[k].hi;
                sum = sum + product;
            }
            out[row] = sum;
        } else {
            pair32 sum = {0.0f, 0.0f};
            for (k = 0; k < 77; ++k)
                sum = add_pair(sum, multiply_pair((pair32){whi[k], wlo[k]}, phi[k]));
            out[row] = sum.hi + sum.lo;
        }
    }
    return 0;
}
