/* Each row is one complete source-target feature vector. Groups contain six rows
 * from a single actor/script/time. The last record is an array of cross moments
 * of group totals. All three regions store unsigned exact integers. */
#include <stddef.h>
#include <stdint.h>

#ifdef HX_BLOCK
extern uint64_t bounded_pair(uint64_t, uint64_t, uint64_t);
#else
extern uint64_t moment_pair(uint64_t, uint64_t, uint64_t);
#endif

static inline uint64_t pack(uint32_t lo, uint32_t hi) {
    return ((uint64_t)hi << 32) | lo;
}

static inline uint64_t add(uint64_t a, uint64_t b, uint32_t m, int native) {
#ifdef HX_BLOCK
    return native ? bounded_pair(a, b, m) : a + b * m;
#else
    return native ? moment_pair(a, b, m) : a + b * m;
#endif
}

static inline uint64_t load_pair(const uint32_t *a, int both) {
    return pack(a[0], both ? a[1] : 0);
}

static inline int store_pair(uint32_t *a, int both, uint64_t z) {
    if (z == UINT32_MAX) return 0;
    a[0] = (uint32_t)z;
    if (both) a[1] = (uint32_t)(z >> 32);
    return 1;
}

/* Never allow the C path to rely on the caller having zeroed the counters.
 * G <= 1820 ensures G * 1530^2 <= 65535 * 255^2 for both paths. */
int hx_groups(const uint8_t *x, size_t bytes, size_t groups, size_t a, size_t b,
              uint32_t *out, size_t count, int native) {
    if (!x || !out || !groups || groups > 1820 || !a || !b || a > 72 || b > 72) return 1;
    const size_t d = a + b;
    const size_t base = d + d * (d + 1) / 2;
    if (bytes != groups * 6 * d || count != base + a * b) return 2;
    for (size_t i = 0; i < count; ++i) out[i] = 0;
    for (size_t g = 0; g < groups; ++g) {
        uint32_t sum[144] = {0};
        for (size_t t = 0; t < 6; ++t) {
            const uint8_t *row = x + (6 * g + t) * d;
            for (size_t i = 0; i < d; i += 2) {
                const int both = i + 1 < d;
                uint64_t v = pack(row[i], both ? row[i+1] : 0);
                uint64_t z = add(load_pair(sum + i, both), v, 1, native);
                if (!store_pair(sum + i, both, z)) return 3;
            }
            size_t p = d;
            for (size_t i = 0; i < d; ++i) {
                for (size_t j = i; j < d; j += 2) {
                    const int both = j + 1 < d;
                    uint64_t v = pack(row[j], both ? row[j+1] : 0);
                    uint64_t z = add(load_pair(out + p, both), v, row[i], native);
                    if (!store_pair(out + p, both, z)) return 3;
                    p += 1 + both;
                }
            }
        }
        for (size_t i = 0; i < d; i += 2) {
            const int both = i + 1 < d;
            uint64_t z = add(load_pair(out + i, both), load_pair(sum + i, both), 1, native);
            if (!store_pair(out + i, both, z)) return 3;
        }
        for (size_t i = 0; i < a; ++i) {
            for (size_t j = 0; j < b; j += 2) {
                const int both = j + 1 < b;
                uint32_t *dst = out + base + i*b + j;
                uint64_t v = load_pair(sum + a + j, both);
#ifdef HX_BLOCK
                /* Both sum lanes and the scalar are at most 1530. Every
                 * prefix stays below UINT32_MAX by the checked group cap. */
                uint64_t z = add(load_pair(dst, both), v, sum[i], native);
#else
                uint64_t z = add(load_pair(dst, both), v, sum[i] & 255, native);
                if (z == UINT32_MAX) return 3;
                z = add(z, v << 8, sum[i] >> 8, native);
#endif
                if (!store_pair(dst, both, z)) return 3;
            }
        }
    }
    return 0;
}
