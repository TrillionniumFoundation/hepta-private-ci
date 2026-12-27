#include <stdint.h>
#include <string.h>

#define Q (UINT64_C(1)<<18)
uint64_t f0(const unsigned char *input, uint64_t bytes, unsigned char *out,
            uint64_t room, unsigned char *scratch, uint64_t capacity) {
    (void)scratch;
    (void)capacity;
    if (bytes!=32 || room<56) return 102;
    uint32_t v[8];
    memcpy(v,input,32);
    const uint64_t b=v[3], n=v[4];
    const uint64_t m=(uint64_t)v[5]+v[6]+v[7];
    if (v[0]==0 || v[1]==0 || v[2]==0 || (uint64_t)v[0]+v[1]+v[2]!=b ||
        n<3 || n>3323 || m>5552) return 100;
    uint64_t next_b=b+n*m;
    if (b%n!=0 || next_b>n*(n+5552)) return 100;
    uint64_t result[7], ranks[3], left=Q;
    for (int i=0;i<3;i++) {
        uint64_t a=v[i], d=v[5+i], scaled=a*Q;
        result[i]=scaled/b;
        left-=result[i];
        ranks[i]=4*(scaled%b)+(2-i);
#ifdef GRADIENT
        result[3+i]=(a*next_b+n*d*b-n*m*a)/b;
#else
        result[3+i]=a+n*d;
#endif
    }
    result[6]=next_b;
    for (int i=0;i<3;i++) {
        uint64_t higher=0;
        for (int j=0;j<3;j++) higher+=ranks[j]>ranks[i];
        result[i]+=left>higher;
    }
    memcpy(out,result,56);
    return 0;
}
