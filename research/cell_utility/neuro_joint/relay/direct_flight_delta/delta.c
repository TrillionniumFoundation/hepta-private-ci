#include <stdint.h>
#include <string.h>

static inline uint64_t load(const uint8_t *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

uint64_t decide(const uint8_t *restrict p, uint64_t n, uint8_t *restrict out, uint64_t size) {
    if(n != 432 || size != 480) return 100;
    for (size_t j = 0; j < 48; j += 8) {
        uint64_t mask = 0;
        for (size_t i = 0; i < 8; i++) mask |= load(p+j+(i+1)*48);
        uint64_t next = load(p+j)^mask;
        memcpy(out+j,&next,8);
        memcpy(out+j+48,&mask,8);
        for (size_t i = 0; i < 8; i++) {
            uint64_t diff = mask & ~load(p+j+(i+1)*48);
            memcpy(out+j+(i+2)*48,&diff,8);
        }
    }
    return 0;
}

typedef uint64_t (*fn)(const uint8_t *,uint64_t,uint8_t *,uint64_t);
uint64_t repeat_frames(fn action, const uint8_t *p, uint64_t n, uint8_t *out, uint64_t size) {
    if(n % 432 || (n/432) != size/480 || size%480) return 100;
    for(size_t i=0; i<n/432; i++) {
        uint64_t ret = action(p+i*432,432,out+i*480,480);
        if(ret) return ret;
    }
    return 0;
}
