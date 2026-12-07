/* Fixed-width FP64 kernels. Build without contraction or fast math. */
#include <stddef.h>
#include <math.h>

static double transition_row(const double *active, const double *stay,
                             const double *up, const double *down, double *out) {
    for (size_t j = 0; j < 26; ++j) {
        double value = stay[j] * active[j];
        if (j > 0) value += up[j-1] * active[j-1];
        if (j < 25) value += down[j+1] * active[j+1];
        out[j] = value;
    }
    return down[0] * active[0];
}

int hepta_polynomial(size_t rows, const double *active, const double *up,
                     const double *down, double duration, size_t count,
                     int order, double *output, double *event) {
    const double delta = duration / (double)count;
    for (size_t row = 0; row < rows; ++row) {
        const size_t base = row * 26;
        double stay[26], upward[26], downward[26], p0[26], p1[26], p2[26], p3[26];
        for (size_t j = 0; j < 26; ++j) {
            stay[j] = 1.0 - delta * (up[base+j] + down[base+j]);
            if (!isfinite(stay[j]) || stay[j] < 0.0) return 1;
            upward[j] = delta * up[base+j];
            downward[j] = delta * down[base+j];
            p0[j] = active[base+j];
        }
        double absorbed = 0.0;
        for (size_t n = 0; n < count; ++n) {
            const double e1 = transition_row(p0, stay, upward, downward, p1);
            if (order == 1) {
                for (size_t j = 0; j < 26; ++j) p0[j] = p1[j];
                absorbed += e1;
                continue;
            }
            const double flux2 = transition_row(p1, stay, upward, downward, p2);
            const double e2 = e1 + flux2;
            if (order == 2) {
                for (size_t j = 0; j < 26; ++j) p0[j] = (p0[j] + p2[j]) / 2.0;
                absorbed += e2 / 2.0;
            } else {
                const double flux3 = transition_row(p2, stay, upward, downward, p3);
                const double e3 = e2 + flux3;
                for (size_t j = 0; j < 26; ++j) {
                    p0[j] = (2.0 * p0[j] + 3.0 * p1[j] + p3[j]) / 6.0;
                }
                absorbed += (3.0 * e1 + e3) / 6.0;
            }
        }
        for (size_t j = 0; j < 26; ++j) output[base+j] = p0[j];
        event[row] = absorbed;
    }
    return 0;
}

void hepta_transition(size_t rows, const double *active, const double *stay,
                      const double *up, const double *down,
                      double *output, double *event) {
    for (size_t row = 0; row < rows; ++row) {
        const size_t base = row * 26;
        for (size_t j = 0; j < 26; ++j) {
            const size_t i = base + j;
            double value = stay[i] * active[i];
            if (j > 0) value += up[i - 1] * active[i - 1];
            if (j < 25) value += down[i + 1] * active[i + 1];
            output[i] = value;
        }
        event[row] = down[base] * active[base];
    }
}

void hepta_tridiagonal(size_t rows, size_t rhs_stride, const double *up,
                       const double *down, const double *rhs, double dt,
                       double *output) {
    for (size_t row = 0; row < rows; ++row) {
        const size_t base = row * 26;
        double diagonal[26], lower[25], upper[25];
        double *value = output + base;
        for (size_t j = 0; j < 26; ++j) {
            diagonal[j] = 1.0 + dt * (up[base+j] + down[base+j]);
            value[j] = rhs[row*rhs_stride+j];
            if (j < 25) {
                lower[j] = (-dt) * up[base+j];
                upper[j] = (-dt) * down[base+j+1];
            }
        }
        for (size_t j = 1; j < 26; ++j) {
            const double factor = lower[j-1] / diagonal[j-1];
            diagonal[j] -= factor * upper[j-1];
            value[j] -= factor * value[j-1];
        }
        value[25] /= diagonal[25];
        for (size_t j = 25; j-- > 0;) {
            value[j] = (value[j] - upper[j] * value[j+1]) / diagonal[j];
        }
    }
}
