#include <stdint.h>
#include <stddef.h>
typedef uint64_t (*tick)(uint64_t,uint64_t,uint64_t);
typedef uint64_t (*mix)(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
#define Q (UINT64_C(1)<<31)
#define CAP (UINT64_C(1)<<62)
#define MASK (Q-1)
static uint64_t direct(uint64_t x,uint64_t y,uint64_t c) {
    return (((x+c)>>31)<<32) | ((y+((x+c)&MASK))>>31);
}
#define MAC(x,a,u,b,w) ((x)+(a)*(u)+(b)*(w))
#define IMPLEMENT(NAME,PAIR,APPLY) \
int NAME(uint64_t *v,const uint32_t *w,uint32_t *out,size_t n,size_t start,size_t end,tick q,mix f,uint64_t *residue) { \
    if(n>2304||start>=end||end>n||!v||!w||!out||!q||!f||!residue||*residue>=Q||w[0]||w[1])return -1; \
    uint64_t c=*residue; \
    for(size_t i=start;i<end;i++){ \
        uint64_t x=v[2*i],y=v[2*i+1]; \
        if(x>CAP-Q||y>CAP-Q)return -2; \
        uint64_t p=PAIR(x,y,c); \
        uint64_t a=p>>32,b=p&UINT64_C(4294967295); \
        if(a+b>Q)return -3; \
        c=(c+x+y)&MASK; \
        out[i]=(uint32_t)(a+b); \
        for(size_t j=i+1;j<n;j++){ \
            size_t k=2*(j-i); \
            v[2*j]=APPLY(v[2*j],a,w[k],b,w[k-2]); \
            v[2*j+1]=APPLY(v[2*j+1],a,w[k+1],b,w[k-1]); \
        } \
    } \
    *residue=c; \
    return 0; \
}
IMPLEMENT(single,direct,MAC)
IMPLEMENT(compiled,q,f)
IMPLEMENT(paired,q,MAC)
