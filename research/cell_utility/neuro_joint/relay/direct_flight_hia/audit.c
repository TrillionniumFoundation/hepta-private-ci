#include <stdint.h>
#include <string.h>

static inline uint64_t load64(const uint8_t *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

uint64_t advance(const uint8_t *events, uint64_t size, const uint8_t *members,
                 uint64_t nm, uint8_t *state, uint64_t ns) {
    if (nm!=256 || ns!=12544 || size<8 || size>65544) return 100;
    uint64_t op=load64(events);
    if (!op && size==72) {
        for (int i=0;i<8;++i)
            if (load64(events+8+8*i)>=384) return 101;
        for (int i=0;i<8;++i)
            memcpy(state+12288+32*i,state+32*load64(events+8+8*i),32);
        return 0;
    }
    if (op!=1 || (size-8)%32) return 100;
    for (uint64_t i=8;i<size;i+=32) {
        uint64_t flags=load64(events+i+24);
        if (load64(events+i)>=8 || load64(events+i+8)>=2 ||
            load64(events+i+16)>=128 || !flags || flags>15) return 101;
    }
    for (uint64_t i=8;i<size;i+=32) {
        uint64_t cell=load64(events+i), arm=load64(events+i+8);
        uint64_t target=load64(events+i+16), flags=load64(events+i+24);
        for (int j=0;j<32;j+=8) {
            uint64_t bit=load64(state+12288+32*cell+j);
            uint64_t mask=load64(members+32*cell+j) & (arm ? ~bit : bit);
            for (int p=0;p<3;++p) {
                uint8_t *dst=state+96*target+32*p+j;
                uint64_t old=load64(dst);
                uint64_t now=(flags & (1u<<p)) ? old|mask : (flags&8 ? old&~mask : old);
                memcpy(dst,&now,8);
            }
        }
    }
    return 0;
}

/* Identical, separately timed in-memory replay driver for either native entry. */
typedef uint64_t (*kernel)(const uint8_t *,uint64_t,const uint8_t *,uint64_t,uint8_t *,uint64_t);
uint64_t repeat_frames(kernel fn,const uint8_t *frames,uint64_t n,
                       const uint8_t *m,uint64_t nm,uint8_t *s,uint64_t ns) {
    uint64_t pos=0;
    while(pos<n) {
        if(n-pos<8) return 110;
        uint64_t bytes=load64(frames+pos);
        pos+=8;
        if(bytes>n-pos) return 110;
        uint64_t status=fn(frames+pos,bytes,m,nm,s,ns);
        if(status) return status;
        pos+=bytes;
    }
    return 0;
}
