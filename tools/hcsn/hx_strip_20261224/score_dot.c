/* Exact 20 by 20 paired dot products. The two byte planes are accumulated
 * independently through the same checked HIA primitive as the moment writer. */
#include <stddef.h>
#include <stdint.h>

extern uint64_t moment_pair(uint64_t a, uint64_t b, uint64_t m);

int hx_apply(const uint16_t *x, const uint16_t *w, size_t n,
             int64_t *out, int native) {
    if (!x || !w || !out || n > 65535) return 1;
    uint64_t pairs[10][20];
    int64_t rows[20] = {0};
    for (size_t i = 0; i < 20; i++) {
        for (size_t j = 0; j < 20; j++) {
            rows[i] += w[20*i+j];
            if (i % 2 == 0)
                pairs[i/2][j] = (uint64_t)w[20*i+j] | ((uint64_t)w[20*(i+1)+j] << 32);
        }
    }
    for (size_t r = 0; r < n; r++) {
        const uint16_t *v = x + r*20;
        int64_t sum = 0;
        for (size_t j = 0; j < 20; j++) sum += v[j];
        for (size_t p = 0; p < 10; p++) {
            uint64_t lo = 0, hi = 0;
            for (size_t j = 0; j < 20; j++) {
                uint64_t pair = pairs[p][j];
                uint64_t a = v[j] & 255, b = v[j] >> 8;
                if (native) {
                    lo = moment_pair(lo, pair, a);
                    hi = moment_pair(hi, pair, b);
                    if (lo == UINT32_MAX || hi == UINT32_MAX) return 2;
                } else {
                    lo += pair*a;
                    hi += pair*b;
                }
            }
            for (size_t k = 0; k < 2; k++) {
                size_t i = 2*p+k;
                int64_t u = (uint32_t)(lo >> (32*k));
                int64_t t = (uint32_t)(hi >> (32*k));
                out[r*20+i] = u + 256*t - INT64_C(32768)*(sum + rows[i] - 20*32768);
            }
        }
    }
    return 0;
}

/* A separate u8 entry halves the calls when both operands fit one byte. */
int hx_apply8(const uint8_t *x, const uint8_t *w, size_t n,
              int64_t *out, int native) {
    if (!x || !w || !out || n > 65535) return 1;
    uint64_t pairs[10][20];
    int64_t rows[20] = {0};
    for (size_t i = 0; i < 20; i++) {
        for (size_t j = 0; j < 20; j++) {
            rows[i] += w[20*i+j];
            if (i % 2 == 0)
                pairs[i/2][j] = (uint64_t)w[20*i+j] | ((uint64_t)w[20*(i+1)+j] << 32);
        }
    }
    for (size_t r = 0; r < n; r++) {
        const uint8_t *v = x + r*20;
        int64_t sum = 0;
        for (size_t j = 0; j < 20; j++) sum += v[j];
        for (size_t p = 0; p < 10; p++) {
            uint64_t t = 0;
            for (size_t j = 0; j < 20; j++) {
                uint64_t pair = pairs[p][j];
                if (native) {
                    t = moment_pair(t, pair, v[j]);
                    if (t == UINT32_MAX) return 2;
                } else {
                    t += pair*v[j];
                }
            }
            for (size_t k = 0; k < 2; k++) {
                size_t i = 2*p+k;
                int64_t u = (uint32_t)(t >> (32*k));
                out[r*20+i] = u - 128*(sum + rows[i] - 20*128);
            }
        }
    }
    return 0;
}
