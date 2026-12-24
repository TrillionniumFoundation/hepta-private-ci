#include <stdint.h>
#include <stddef.h>

extern uint64_t byte_mix(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);

static inline uint64_t expanded(uint64_t a) {
    uint64_t even = (a & 85U) * 4398314962945ULL;
    uint64_t odd = ((a >> 1) & 85U) * 4398314962945ULL;
    uint64_t pick = 281479271743489ULL;
    return ((even & pick) + ((odd & pick) << 8)) * (a >> 8);
}

static inline uint64_t plain(const uint64_t *p) {
    uint64_t total = 0, value = 0;
    for (int k=0; k<6; ++k) {
        if (p[k] > 65535U) return UINT32_MAX;
        total += p[k] >> 8;
    }
    if (!total || total > 251U) return UINT32_MAX;
    for (int k=0; k<6; ++k) value += expanded(p[k]);
    return value;
}

// Contiguous caller-owned (rows,6) input and (rows,) output. Keep rejections as values.
int run_mix(const uint64_t *p, uint64_t *dst, size_t rows, int hia) {
    if (!p || !dst || !rows || rows > SIZE_MAX / (6*sizeof(*p))) return -1;
    for (size_t i=0; i<rows; ++i,p+=6)
        dst[i] = hia ? byte_mix(p[0],p[1],p[2],p[3],p[4],p[5]) : plain(p);
    return 0;
}
