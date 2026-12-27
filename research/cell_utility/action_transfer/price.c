/* Same local Linux x86-64 ABI, unaligned little-endian loads. */
#include <stdint.h>
#include <string.h>

static uint64_t load32(const unsigned char *p) {
    uint32_t v;
    memcpy(&v,p,4);
    return v;
}

uint64_t f0(const unsigned char *p, uint64_t size, unsigned char *out,
            uint64_t capacity, unsigned char *scratch, uint64_t extra) {
    (void)scratch;
    (void)extra;
    if (size<20 || capacity<16) return 102;
    uint64_t n=load32(p+4), e=load32(p+8), pos=load32(p+12), neg=load32(p+16);
    uint64_t t=pos+neg;
    if (load32(p)!=826496577 || !n || n>262144 || !e || e>t || t>1000000)
        return 100;
    if (size!=20+n*16) return 102;
    uint64_t score=0, index=0;
    p+=20;
    for (uint64_t i=0;i<n;i++,p+=16) {
        uint64_t a=load32(p), h=load32(p+4), f=load32(p+8), y=load32(p+12);
        if (a>e || h>pos || f>neg || y!=h+neg-f || a>y || e-a>t-y || (a==e && y!=t))
            return 101;
        uint64_t key=((a*1000001+h)*1000001+neg-f)+1;
        if (10*f<=neg && key>score) {
            score=key;
            index=i;
        }
    }
    if (!score) return 103;
    memcpy(out,&index,8);
    memcpy(out+8,&score,8);
    return 0;
}
