#include <stdint.h>
#include <stddef.h>
typedef uint64_t (*tick)(uint64_t);
typedef uint64_t (*mix)(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
#define CAP (UINT64_C(1)<<62)

#define MAKE(NAME,READ,APPLY) \
int NAME(uint64_t *v,const uint32_t *w,uint32_t *out,size_t n,size_t start,size_t end,tick q,mix f) { \
    if(n>2304||start>=end||end>n||!v||!w||!out||!q||!f||w[0]||w[1])return -1; \
    for(size_t i=start;i<end;i++){ \
        if(v[2*i]>CAP||v[2*i+1]>CAP)return -2; \
        uint64_t a=READ(v[2*i]), b=READ(v[2*i+1]); \
        if(a+b>(UINT64_C(1)<<31))return -3; \
        out[i]=(uint32_t)(a+b); \
        for(size_t j=i+1;j<n;j++){ \
            size_t k=2*(j-i); \
            v[2*j]=APPLY(v[2*j],a,w[k],b,w[k-2]); \
            v[2*j+1]=APPLY(v[2*j+1],a,w[k+1],b,w[k-1]); \
        } \
    } \
    return 0; \
}
#define PLAIN(x,a,u,b,w) ((x)+(a)*(u)+(b)*(w))
#define DOWN(x) ((x)>>31)
MAKE(single,DOWN,PLAIN)
MAKE(compiled,q,f)
