/* Initial positive counts, variant, then a causal sequence of categories. */
#include <stdint.h>
#include <string.h>

static uint64_t load32(const unsigned char *p) {
    uint32_t x;
    memcpy(&x,p,4);
    return x;
}

static uint64_t update(uint64_t a,uint64_t h,uint64_t y,uint64_t variant) {
    return variant ? ((h+1)*a+h*y-a)/h : a+y;
}

uint64_t f0(const unsigned char *p,uint64_t size,unsigned char *out,uint64_t room,
            unsigned char *extra,uint64_t space) {
    (void)extra;
    (void)space;
    if (size<16 || room<24) return 102;
    uint64_t a=load32(p), b=load32(p+4), c=load32(p+8), variant=load32(p+12), h=a+b+c;
    if (!a || !b || !c || variant>1) return 100;
    if (h>UINT32_MAX || size-16>UINT32_MAX-h) return 103;
    for (uint64_t i=16;i<size;i++,h++) {
        uint64_t v=p[i];
        if (v>=3) return 101;
        a=update(a,h,v==0,variant);
        b=update(b,h,v==1,variant);
        c=update(c,h,v==2,variant);
    }
    memcpy(out,&a,8);
    memcpy(out+8,&b,8);
    memcpy(out+16,&c,8);
    return 0;
}
