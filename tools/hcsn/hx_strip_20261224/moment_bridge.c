#include <stddef.h>
#include <stdint.h>

/* HIA computes two checked unsigned multiply-adds. C only addresses the lanes. */
extern uint64_t moment_pair(uint64_t a, uint64_t b, uint64_t m);

static inline uint64_t lanes(uint64_t low, uint64_t high) {
    return low | (high << 32);
}

int make_record(const uint8_t *points, size_t n, size_t d, uint32_t *out, size_t size) {
    if (!points || !out || n == 0 || n > 65535 || d == 0 || d > 513 ||
        size != d*(d+1)/2 + 10*d) return 1;
    const size_t stride = d + 10;
    for (size_t r = 0; r < n; ++r) {
        const uint8_t *p = points+r*stride;
        if (p[d-1] != 255) return 2;
        size_t k = 0;
        for (size_t i = 0; i < d; ++i) {
            if (p[i] == 0) {
                k += stride-i;
                continue;
            }
            for (size_t j = i; j < stride; j += 2) {
                const int both = j+1 < stride;
                const uint64_t prev = lanes(out[k], both ? out[k+1] : 0);
                const uint64_t next = lanes(p[j], both ? p[j+1] : 0);
                const uint64_t z = moment_pair(prev, next, p[i]);
                if (z == UINT32_MAX) return 3;
                out[k++] = (uint32_t)z;
                if (both) out[k++] = (uint32_t)(z >> 32);
            }
        }
    }
    return 0;
}

int combine(const uint32_t *lhs, const uint32_t *rhs, uint32_t *out, size_t count) {
    if (!lhs || !rhs || !out || count == 0 || count > 136971) return 1;
    for (size_t i = 0; i < count; i += 2) {
        const int both = i+1 < count;
        const uint64_t a = lanes(lhs[i], both ? lhs[i+1] : 0);
        const uint64_t b = lanes(rhs[i], both ? rhs[i+1] : 0);
        const uint64_t z = moment_pair(a, b, 1);
        if (z == UINT32_MAX) return 2;
        out[i] = (uint32_t)z;
        if (both) out[i+1] = (uint32_t)(z >> 32);
    }
    return 0;
}
