/* Matching little-endian finite histogram ABI. Host supplies disjoint buffers. */
#include <stdint.h>
#include <stddef.h>

static uint64_t get(const uint8_t *p) {
    return p[0] + 256u*p[1];
}

static void put(uint8_t *p, uint64_t v) {
    for (unsigned j = 0; j < 8; ++j) {
        p[j] = (uint8_t)v;
        v >>= 8;
    }
}

static uint64_t score(uint64_t j) {
    return j + (j >= 6 ? 95 : 0);
}

uint64_t f0(const uint8_t *p, size_t len, uint8_t *out, size_t cap, uint8_t *work, size_t free_bytes) {
    (void)work;
    (void)free_bytes;
    if (len < 8 || get(p) != 12614) return 1;
    uint64_t n = get(p+2), k = get(p+4), rows = get(p+6);
    if (!n || k > n || !rows || rows > 64 || len != 8 + 4*rows) return 1;
    if (cap < 40) return 4;
    uint64_t previous = 204, keep = k, mass = 0, all = 0, worst = 0;
    for (size_t j=8; j < len; j+=4) {
        uint64_t a = p[j], b = p[j+1], c = get(p+j+2);
        if (a > 7 || b > 7 || !c) return 2;
        uint64_t gap = 102 + score(b) - score(a);
        if (gap > previous || mass+c > n) return 2;
        mass += c;
        previous = gap;
        uint64_t take = c < keep ? c : keep;
        keep -= take;
        all += c*gap;
        worst += (c-take)*gap;
    }
    if (mass != n) return 2;
    worst += k*previous;
    uint64_t bound = 3*n;
    for (unsigned t=0; t < 7; ++t) {
        uint64_t pos=0, neg=0;
        for (size_t j=8; j < len; j+=4) {
            uint64_t c = get(p+j+2);
            if (p[j] <= t && t < p[j+1]) pos += c;
            if (p[j+1] <= t && t < p[j]) neg += c;
        }
        if (neg && n+pos-neg < bound) bound = n+pos-neg;
    }
    int cdf = n+2*k <= bound;
    put(out, cdf && worst > 102*n);
    put(out+8, cdf);
    put(out+16, bound);
    put(out+24, all);
    put(out+32, worst);
    return 0;
}
