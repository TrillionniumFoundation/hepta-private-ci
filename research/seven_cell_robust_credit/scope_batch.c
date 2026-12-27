/* Host packing and array traversal only. Every update calls a pinned HIA function. */
#include <math.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

#define ONE (INT64_C(1) << 56)
#define LIMIT (ONE * 122 / 125)
typedef uint64_t (*step_fn)(uint64_t, uint64_t, uint64_t, uint64_t);

static uint64_t pack(uint64_t x, uint64_t y) {
    return (x << 32) | y;
}

/* All arithmetic after input truncation is exact. Finite input in [0,1]. */
static int prepare(const double *v, size_t stride, int n, int tight, uint64_t *ans) {
    int64_t t[5];
    const int64_t unit = INT64_C(1) << (56-n), q = INT64_C(1) << n;
    for (size_t k = 0; k < 5; ++k) {
        double x = v[k*stride];
        if (!isfinite(x) || x < 0 || x > 1) return 1;
        t[k] = (int64_t)(x * 0x1p56);
    }
    if (t[0]+t[1]>LIMIT || t[3]>LIMIT ||
        t[0]+t[1]+t[2]>ONE || t[3]+t[4]>ONE) return 2;
    if (!tight) {
        for (int k=0; k<5; ++k) ans[k]=(uint64_t)(t[k]/unit);
        return 0;
    }
    for (int i=0; i<=3; i+=3) {
        const int64_t a=t[i], b=i ? 0 : t[1], r=i ? t[4] : t[2];
        int64_t best=INT64_MAX;
        for (int64_t u=a/unit; u<=(a+unit-1)/unit; ++u) {
            for (int64_t w=b/unit; w<=(b+unit-1)/unit; ++w) {
                if (u+w>q*122/125) continue;
                const int64_t p=u*unit-a, s=w*unit-b;
                const int64_t center=2*r-p-s;
                int64_t z=center<0 ? 0 : (center+unit-1)/(2*unit);
                if (z>q-u-w) z=q-u-w;
                const int64_t score=llabs(p)+llabs(s)+llabs(2*z*unit-center);
                if (score<best) {
                    best=score;
                    ans[i]=(uint64_t)u;
                    if (!i) ans[1]=(uint64_t)w;
                    ans[i ? 4 : 2]=(uint64_t)z;
                }
            }
        }
        if (best>2*unit) return 3;
    }
    return 0;
}

int scope_words(const double *v, int n, int tight, uint64_t *ans) {
    if (!v || !ans || (n!=24 && n!=31) || (tight!=0 && tight!=1)) return -1;
    return prepare(v,1,n,tight,ans);
}

int scope_batch(step_fn step, const double *v, size_t batch, size_t times, size_t width,
                int n, int tight, uint64_t *out) {
    if (!step || !v || !out || !batch || !times || !width || batch>32 ||
        times>64 || width>4096 || (n!=24 && n!=31) || (tight!=0 && tight!=1)) return -1;
    const size_t total = batch * times * width;
    const uint64_t q = UINT64_C(1) << n, initial=pack(q/2,q/2);
    for (size_t j=0; j<total; ++j) {
        uint64_t c[5];
        int code=prepare(v+j,total,n,tight,c);
        if (code) return code;
        uint64_t state=(j/width)%times ? out[j-width] : initial;
        uint64_t next=step(state,pack(c[0],c[1]),pack(c[2],c[3]),c[4]);
        if ((next>>32)>q || (next & UINT32_MAX)>q) return 4;
        out[j]=next;
    }
    return 0;
}
