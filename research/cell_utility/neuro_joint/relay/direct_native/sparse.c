/* Same little-endian borrowed buffers. Range admission is performed by the host. */
#include <stdint.h>
#include <string.h>

typedef unsigned __int128 u128;

static inline uint16_t u16_at(const uint8_t *p) {
    uint16_t x;
    memcpy(&x,p,2);
    return x;
}

static inline uint32_t u32_at(const uint8_t *p) {
    uint32_t x;
    memcpy(&x,p,4);
    return x;
}

uint64_t sparse(const uint8_t *ends, uint64_t el,
                const uint8_t *data, uint64_t dl,
                const uint8_t *vec, uint64_t vl,
                uint8_t *out, uint64_t ol) {
    if (el<4 || el>4*512 || el%4 || dl>10*66048 || dl%10 ||
        vl<16 || vl>16*512 || vl%16 || ol!=el*4) return 100;
    uint32_t prev=0;
    for (uint64_t i=0; i<el; i+=4) {
        const uint32_t end=u32_at(ends+i);
        if (end<prev || end>dl/10) return 101;
        prev=end;
    }
    if (prev!=dl/10) return 101;
    for (uint64_t i=0; i<dl; i+=10) {
        if (u16_at(data+i)>=vl/16) return 102;
    }
    uint32_t at=0;
    for (uint64_t i=0; i<el; i+=4) {
        const uint32_t end=u32_at(ends+i);
        u128 sum=0;
        for (; at<end; ++at) {
            const uint8_t *pair=data+10*at;
            int64_t a;
            u128 b;
            memcpy(&a,pair+2,8);
            memcpy(&b,vec+16*u16_at(pair),16);
            sum+=(u128)a*b;
        }
        memcpy(out+4*i,&sum,16);
    }
    return 0;
}
