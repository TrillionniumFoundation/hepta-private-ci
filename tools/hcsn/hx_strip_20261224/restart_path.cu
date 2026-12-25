#ifdef __CUDACC__
#define INLINE __device__ __forceinline__
#define KERNEL extern "C" __global__
#else
#include <cmath>
#define INLINE inline
#define KERNEL extern "C"
#endif
// @@PRICE@@
INLINE void path(int worker, const float *x, const float *coeff, float *tape, float *out, int n,
                 int t, int d, int op) {
    const int base = (worker / d) * t * d + (worker % d);
    const int plane = n * t;
    float h = 0.0f, m = 0.0f;
    if (op == 3) {
        for (int j = t - 1; j >= 0; --j) {
            int i = base + j * d;
            m -= .25f * h;
            h = x[i] * tape[i] + (.125f * m) * tape[plane + i] + (.24f * h) * tape[2 * plane + i];
            out[i] = h;
            m *= .875f;
        }
        return;
    }
    Params p(coeff);
    for (int j = 0; j < t; ++j) {
        int i = base + j * d;
        Point v{};
        if (op == 2) {
            out[i] = unprice(x[i], p, v.z) - h;
        } else {
            v = price(x[i] + h, p, 1);
            out[i] = v.q;
        }
        if (!(v.z >= -.5f && v.z <= 1.f)) {
            out[i] = nanf("");
            return;
        }
        auto f = features(coeff + 7, v.z, 0);
        m = .875f * m + .125f * f.c;
        h = .24f * f.p - .25f * m;
        if (op == 1) {
            tape[i] = v.dq;
            tape[plane + i] = v.dz * f.dc;
            tape[2 * plane + i] = v.dz * f.dp;
        }
    }
}
KERNEL void hx(const float *x, const float *coeff, float *tape, float *out, int n, int t, int d,
               int op) {
#ifdef __CUDACC__
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx < n)
        path(idx, x, coeff, tape, out, n, t, d, op);
#else
    for (int idx = 0; idx < n; ++idx)
        path(idx, x, coeff, tape, out, n, t, d, op);
#endif
}
