#include <stdint.h>
#include <string.h>

static inline uint64_t load(const uint8_t *p) {
    uint64_t word;
    memcpy(&word,p,8);
    return word;
}

uint64_t decide(const uint8_t *p, uint64_t n, uint8_t *out, uint64_t size) {
    if(n != 264 || size != 64) return 100;
    uint64_t code = load(p);
    if(code >= 4) return 101;
    for(size_t i = 8; i < 264; i+=32) {
        uint64_t m = load(p+i), profile = load(p+i+8);
        uint64_t a = load(p+i+16), valid = load(p+i+24);
        if(m>7 || profile>2 || valid>1 || a != (1^((m>>profile)&1))) return 101;
    }
    for(size_t i = 8; i < 264; i+=32) {
        uint64_t m = load(p+i), a = load(p+i+16), valid = load(p+i+24);
        uint64_t flag = !valid && (code == 3 || (code == 1 && !a) || (code == 2 && m));
        memcpy(out+(i-8)/4,&flag,8);
    }
    return 0;
}

typedef uint64_t (*fn)(const uint8_t *,uint64_t,uint8_t *,uint64_t);
uint64_t repeat_frames(fn action, const uint8_t *p, uint64_t n, uint8_t *out, uint64_t size) {
    if(n % 264 || (n/264)*64 != size) return 100;
    for(size_t i = 0; i<n/264; i++) {
        uint64_t ret = action(p+i*264,264,out+i*64,64);
        if(ret) return ret;
    }
    return 0;
}
