#include <cmath>
#include <cstdint>

#ifndef HCSN_GRID
#define HCSN_GRID 1024
#endif
static_assert(HCSN_GRID == 64 || HCSN_GRID == 128 || HCSN_GRID == 256 || HCSN_GRID == 1024);
constexpr float rate = 5.f * HCSN_GRID;

// All arrays use row-major order. No power-of-two padding or clock limit.
// The caller owns the buffers, initializes the three planes and validates sizes.
extern "C" void roll_forward(int mode, long batches, long time, long width, float center,
                             const float *tab, const float *input, float *state, float *path,
                             float *tape) {
    const long stride = batches * width;
    for (long n = 0; n < batches; ++n) {
        for (long t = 0; t < time; ++t) {
            for (long i = 0; i < width; ++i) {
                const long k = n * width + i, l = (n * time + t) * width + i;
                const float b = state[k], d = input[l];
                if (mode >= 2) {
                    float v = 0.35f * b + 0.65f * d;
                    float s;
                    if (mode == 2) {
                        s = v = std::tanh(v);
                    } else if (mode == 3) {
                        s = v;
                    } else {
                        v = 0.7f * b + d;
                        s = float(v >= 0.5f);
                        if (tape) {
                            float q = 1.f + 2.f * std::fabs(v - 0.5f);
                            tape[l] = 1.f / (q * q);
                        }
                        v -= 0.5f * s;
                    }
                    state[k] = v;
                    path[l] = s;
                    continue;
                }
                const float u = state[k + stride], v = state[k + 2 * stride];
                const float a = mode == 0 ? 1.f - u - v : 1.f;
                const float z = std::tanh(d);
                const float x = (-0.085f * z - 0.015f * b) * rate + HCSN_GRID * 0.5f;
                // Invalid states or NaNs are rejected on the Python side. Keep
                // the LUT index in range even when an arithmetic error propagates.
                int j = x >= 0.f && x <= HCSN_GRID + 0.01f ? int(x + 0.5f) : 0;
                const float r = x - j;
                const float p = 0.5f - r, q = 0.5f + r;
                const float *m = tab + 2 * j + 2;
                const float f = m[0] + 0.5f * p * p * (m[-2] - m[0]) + 0.5f * q * q * (m[2] - m[0]);
                const float h = m[1] + 0.5f * p * p * (m[-1] - m[1]) + 0.5f * q * q * (m[3] - m[1]);
                const float w = std::tanh(a * h - center);
                path[l] = state[k] = 0.35f * b + 0.65f * w;
                state[k + stride] = mode == 0 ? v : 0.f;
                state[k + 2 * stride] = mode == 0 ? a * f : 0.f;
                if (tape) {
                    const float dh = rate * (p * (m[1]-m[-1]) + q * (m[3]-m[1]));
                    const float df = rate * (p * (m[0]-m[-2]) + q * (m[2]-m[0]));
                    const float db = 0.65f * (1.f - w * w);
                    float *g = tape + 5 * l;
                    g[0] = db * a * dh;
                    g[1] = mode == 0 ? db * h : 0.f;
                    g[2] = mode == 0 ? a * df : 0.f;
                    g[3] = mode == 0 ? f : 0.f;
                    g[4] = -0.085f * (1.f - z * z);
                }
            }
        }
    }
}

extern "C" void roll_reverse(int mode, long batches, long time, long width,
                             const float *path, const float *tape, const float *readout,
                             float *state, float *current) {
    const long stride = batches * width;
    for (long n = 0; n < batches; ++n) {
        for (long t = time; t-- > 0;) {
            for (long i = 0; i < width; ++i) {
                const long k = n * width + i, l = (n * time + t) * width + i;
                float y = state[k] + readout[l];
                if (mode >= 2) {
                    if (mode == 4) {
                        float v = state[k] + tape[l] * (readout[l] - 0.5f * state[k]);
                        state[k] = 0.7f * v;
                        current[l] = v;
                    } else {
                        if (mode == 2) y *= 1.f - path[l] * path[l];
                        state[k] = 0.35f * y;
                        current[l] = 0.65f * y;
                    }
                    continue;
                }
                const float *g = tape + 5 * l;
                const float u = state[k + stride], v = state[k + 2 * stride];
                const float dx = y * g[0] + v * g[2];
                const float da = y * g[1] + v * g[3];
                current[l] = dx * g[4];
                state[k] = 0.35f * y - 0.015f * dx;
                state[k + stride] = -da;
                state[k + 2 * stride] = (mode == 0 ? u : 0.f) - da;
            }
        }
    }
}
