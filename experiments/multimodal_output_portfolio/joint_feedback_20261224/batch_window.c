/* Identical host loop for admitted HIA and compiled C selectors. Row cost < 3.9. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

typedef uint32_t (*selector)(uint32_t,uint32_t,uint32_t,uint32_t,uint32_t);

uint32_t direct(uint32_t a,uint32_t b,uint32_t c,uint32_t d,uint32_t e) {
    uint32_t i=0, lo=a;
    if (b<lo) { lo=b; i=1; }
    if (c<lo) { lo=c; i=2; }
    if (d<lo) { lo=d; i=3; }
    if (e<lo) { i=4; }
    return i;
}

int apply_batch(const double *data, size_t n, selector choose, int64_t *out) {
    for (size_t row=0; row<n; row++) {
        const double *p=data+5*row;
        uint32_t a[5];
        for (size_t i=0; i<5; i++) {
            if (!(p[i]>=0 && p[i]<3.9)) return 1;
            a[i]=(uint32_t)nearbyint(1073741824.*p[i]);
        }
        uint32_t u=choose(a[0],a[1],a[2],a[3],a[4]);
        if (u>=5) return 2;
        for (uint32_t i=0; i<5; i++)
            if (a[i]==a[u] && (p[i]<p[u] || (p[i]==p[u] && i<u))) u=i;
        out[row]=u;
    }
    return 0;
}
