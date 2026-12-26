#include <stdint.h>
#include <string.h>

static uint64_t read64(const uint8_t *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

uint64_t replay(const uint8_t *restrict p,uint64_t len,
                uint8_t *restrict out,uint64_t size) {
    uint64_t rows=size/16;
    if (rows>384 || len!=16+24*rows || size!=16*rows) return 100;
    uint64_t mode=read64(p),day=read64(p+8);
    if (mode>1 || day<1 || day>12) return 101;
    uint64_t previous=0;
    for (unsigned i=0;i<rows;i++) {
        const uint8_t *r=p+16+24*i;
        uint64_t key=read64(r),n=key&15,s=read64(r+8),y=read64(r+16);
        uint64_t slot=key>>4;
        if (slot<=previous || slot>384 || n>=day || s>n*(UINT32_MAX-1) || y>=UINT32_MAX)
            return 101;
        previous=slot;
    }
    for (unsigned i=0;i<rows;i++) {
        const uint8_t *r=p+16+24*i;
        uint64_t key=read64(r),n=key&15,s=read64(r+8),y=read64(r+16);
        if (mode==1 && n>0) s=((n+1)*s+n*y-s)/n;
        else s+=y;
        key++;
        memcpy(out+16*i,&key,8);
        memcpy(out+16*i+8,&s,8);
    }
    return 0;
}

typedef uint64_t (*action)(const uint8_t*,uint64_t,uint8_t*,uint64_t);
uint64_t drive(action fn,const uint8_t *p,uint64_t n,
               uint8_t *out,uint64_t size,uint64_t times) {
    for (uint64_t i=0;i<times;i++) {
        uint64_t status=fn(p,n,out,size);
        if (status) return status;
    }
    return 0;
}
