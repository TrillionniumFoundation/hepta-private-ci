/* Fixed local projections and the original Q8 packet. Each input column j
 * belongs to shard j % 8. Fused contraction disabled in the build. */
#include <fenv.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

#define D 320
#define WIDTH 5
#define PARTS 8
#define TERMS (PARTS * WIDTH)
#define REMOTE (TERMS - WIDTH)

#define PROJECT(type) \
    type sums[TERMS] = {0}; \
    for (int j = 0; j < D; ++j) { \
        const type value = x[i*D+j]; \
        if (value == 0) continue; \
        type *dst = sums + (j % PARTS)*WIDTH; \
        const type *src = w + j*WIDTH; \
        for (int k = 0; k < WIDTH; ++k) dst[k] += value*src[k]; \
    }

int emit(int n, const float *x, const double *w, const double *step,
         double *root, int8_t *bytes) {
    if (fegetround() != FE_TONEAREST) return -1;
    for (int j = 0; j < REMOTE; ++j)
        if (!isfinite(step[j]) || step[j] <= 0.) return -2;
    for (int i = 0; i < n; ++i) {
        PROJECT(double)
        for (int j = 0; j < TERMS; ++j)
            if (!isfinite(sums[j])) return -3;
        memcpy(root + i*WIDTH, sums, WIDTH*sizeof(double));
        for (int j = 0; j < REMOTE; ++j) {
            double q = sums[WIDTH+j] / step[j];
            q = q > 127. ? 127. : (q < -127. ? -127. : q);
            bytes[i*REMOTE+j] = (int8_t)nearbyint(q);
        }
    }
    return 0;
}

int expand(int n, const double *root, const int8_t *bytes, const double *step,
           float *features, double *total) {
    for (int i = 0; i < n; ++i) {
        double values[TERMS];
        memcpy(values, root+i*WIDTH, WIDTH*sizeof(double));
        for (int j = 0; j < REMOTE; ++j) {
            int code = bytes[i*REMOTE+j];
            if (code == -128) return -4;
            values[WIDTH+j] = code*step[j];
        }
        for (int k = 0; k < WIDTH; ++k) {
            double acc = values[k];
            for (int j = 1; j < PARTS; ++j) acc += values[j*WIDTH+k];
            total[i*WIDTH+k] = acc;
        }
        float *out = features+i*241;
        *out++ = 1.f;
        for (int j = 0; j < TERMS; ++j) *out++ = (float)values[j];
        for (int j = 0; j < PARTS; ++j) {
            const double *a = values+j*WIDTH;
            const double *b = values+((j+1)%PARTS)*WIDTH;
            for (int k = 0; k < WIDTH; ++k)
                for (int l = 0; l < WIDTH; ++l)
                    *out++ = (float)(a[k]*b[l]);
        }
    }
    return 0;
}

int project_bp(int n, const float *x, const float *w, float *out) {
    for (int i = 0; i < n; ++i) {
        PROJECT(float)
        for (int j = 0; j < PARTS; ++j) {
            for (int k = 0; k < WIDTH; ++k)
                if (!isfinite(sums[j*WIDTH+k])) return -5;
            memcpy(out+(j*n+i)*WIDTH,sums+j*WIDTH,WIDTH*sizeof(float));
        }
    }
    return 0;
}

int gradient_bp(int n, const float *x, const float *delta, float *out) {
    memset(out,0,D*WIDTH*sizeof(float));
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < D; ++j) {
            const float value = x[i*D+j];
            if (value == 0.f) continue;
            float *dst = out+j*WIDTH;
            const float *src = delta+((j%PARTS)*n+i)*WIDTH;
            for (int k = 0; k < WIDTH; ++k) dst[k] += value*src[k];
        }
    }
    return 0;
}
