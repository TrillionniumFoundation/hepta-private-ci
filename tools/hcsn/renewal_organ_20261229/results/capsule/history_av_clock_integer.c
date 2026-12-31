/* Two six-state clocks through the Linux x86_64 HIA v8 ABI. States are opaque words. */
#include <fenv.h>
#include <stdint.h>
#include <math.h>
#include <string.h>
typedef uint64_t word;
typedef word (*fn2)(word,word);
typedef word (*fn3)(word,word,word);
typedef word (*fn4)(word,word,word,word);
typedef word (*fn6)(word,word,word,word,word,word);
#define HALF (UINT64_C(1)<<48)
#define DOUBLE_HALF UINT64_C(0x3fe0000000000000)
_Static_assert(sizeof(double)==sizeof(word),"binary64 words");

static int check(unsigned n,unsigned t,const int8_t *x,uint16_t *out) {
    return x && out && 0<n && n<=65536 && 0<t && t<=21;
}
int integer(unsigned n,unsigned t,const int8_t *x,uint16_t *out,word *trace,
            fn2 fast,fn2 slow,fn3 boundary,fn6 score) {
    if (!check(n,t,x,out)||!fast||!slow||!boundary||!score) return -1;
    for (unsigned i=0;i<n;i++) {
        word a=HALF,b=a,c=a,d=a,e=a,f=a;
        for (unsigned j=0;j<t;j++) {
            unsigned k=i*t+j;
            word u=(word)(x[k]+1);
            if (u>2) return -2;
            word v=2-u;
            e=boundary(u,e,c);
            f=boundary(v,f,d);
            a=fast(u,a);
            b=fast(v,b);
            c=slow(u,c);
            d=slow(v,d);
            word z=score(a,b,c,d,e,f);
            if (z>32768) return -3;
            out[k]=(uint16_t)z;
            if (trace) {
                word s[6]={a,b,c,d,e,f};
                memcpy(trace+6*k,s,sizeof s);
            }
        }
    }
    return 0;
}
int binary(unsigned n,unsigned t,const int8_t *x,uint16_t *out,word *trace,
           fn4 ready,fn4 boundary,fn2 diff,fn4 score) {
    if (!check(n,t,x,out)||!ready||!boundary||!diff||!score||fegetround()!=FE_TONEAREST) return -1;
    for (unsigned i=0;i<n;i++) {
        word a=DOUBLE_HALF,b=a,c=a,d=a,e=a,f=a;
        for (unsigned j=0;j<t;j++) {
            unsigned k=i*t+j;
            word u=(word)(x[k]+1);
            if (u>2) return -2;
            e=boundary(2,u,e,c);
            f=boundary(3,u,f,d);
            a=ready(0,u,0,a);
            b=ready(1,u,0,b);
            c=ready(2,u,e,c);
            d=ready(3,u,f,d);
            word z=score(0,diff(a,b),diff(e,f),diff(c,d));
            double y;
            memcpy(&y,&z,sizeof y);
            if (!isfinite(y)) return -3;
            y=nearbyint(16384.0*y);
            out[k]=(uint16_t)(y>16384.0 ? 32768.0:y< -16384.0 ? 0.0:y+16384.0);
            if (trace) {
                word s[6]={a,b,c,d,e,f};
                memcpy(trace+6*k,s,sizeof s);
            }
        }
    }
    return 0;
}
