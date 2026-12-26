#include <stdint.h>
#include <string.h>

static uint64_t read64(const uint8_t *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

uint64_t replay(const uint8_t *restrict p, uint64_t n,
                uint8_t *restrict out, uint64_t size) {
    if (n!=1072 || size!=4224) return 100;
    uint64_t c=read64(p), spin=read64(p+8);
    if ((c!=4 && c!=6) || (spin!=0 && spin!=4)) return 101;
    for (unsigned pass=0; pass<2; pass++) {
        uint64_t left=336;
        for (unsigned i=0; i<132; i++) {
            uint64_t s=read64(p+16+8*i), a=left/(7*c);
            if (a>8) a=8;
            if (s>a) return 101;
            uint64_t cost=s ? c*(6*s+a) : 0;
            left-=cost;
            if (pass) {
                uint64_t mask=0;
                for (unsigned k=0; k<a; k++)
                    mask|=UINT64_C(1)<<((i+i/11+spin+k)%8);
                uint64_t row[4]={mask,7*a*c,cost,left};
                memcpy(out+32*i,row,sizeof(row));
            }
        }
    }
    return 0;
}

typedef uint64_t (*action)(const uint8_t*, uint64_t, uint8_t*, uint64_t);
uint64_t drive(action fn, const uint8_t *p, uint64_t n,
               uint8_t *out, uint64_t size, uint64_t times) {
    for (uint64_t i=0; i<times; i++) {
        uint64_t status=fn(p,n,out,size);
        if (status) return status;
    }
    return 0;
}
