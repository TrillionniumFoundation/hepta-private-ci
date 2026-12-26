#include <stdint.h>
#include <string.h>

uint64_t decide(const uint8_t *restrict p, uint64_t n, uint8_t *restrict out, uint64_t size) {
    if(n != 16 || size != 64) return 100;
    uint64_t a, b;
    memcpy(&a,p,8);
    memcpy(&b,p+8,8);
    if (!a || (a & b) || (a | b) >= 256) return 101;
    uint64_t plus = 40320u/__builtin_popcount((unsigned)(a|b));
    uint64_t minus = b ? plus-40320u/__builtin_popcount((unsigned)b) : 0;
    for (size_t i = 0; i < 8; i++) {
        uint64_t flag = 1u << i;
        uint64_t val = (a & flag) ? plus : (b & flag) ? minus : 0;
        memcpy(out+8*i,&val,8);
    }
    return 0;
}

typedef uint64_t (*fn)(const uint8_t *,uint64_t,uint8_t *,uint64_t);
uint64_t repeat_frames(fn action, const uint8_t *p, uint64_t n, uint8_t *out, uint64_t size) {
    if(n % 16 || (n/16) != size/64 || size%64) return 100;
    for(size_t i=0; i<n/16; i++) {
        uint64_t ret = action(p+i*16,16,out+i*64,64);
        if(ret) return ret;
    }
    return 0;
}
