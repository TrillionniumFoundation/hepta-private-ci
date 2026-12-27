#include <stdint.h>
#include <string.h>

#define Q (UINT64_C(1)<<18)
uint64_t f0(const unsigned char *input, uint64_t bytes, unsigned char *out,
            uint64_t room, unsigned char *scratch, uint64_t capacity) {
    (void)scratch;
    (void)capacity;
    if (bytes!=24 || room<56) return 102;
    uint32_t v[6];
    memcpy(v,input,24);
    uint64_t a=v[0],t=v[1],c=v[2],m=v[3],d=v[4],s=v[5];
    if (a<4 || a>7 || a==5 || t>8 || c>t || m>56 || d>m || s<1 || s>2) return 100;
    uint64_t T=8+t,x=a+c,B=T+m;
    uint64_t u=64*(m/8)+(m%8)*(m%8);
    uint64_t K=16*m+m*m+u+(m==0);
    uint64_t P=8*m*B, D=T*K;
#ifdef FUSED
    uint64_t num=(D-8*m*m)*x+8*m*T*d;
    uint64_t den=D*T;
#else
    uint64_t num=(D-P)*B*x+P*T*(x+d);
    uint64_t den=D*T*B;
#endif
    uint64_t first=(2*Q*num+den)/(2*den);
    uint64_t other=Q-first;
    uint64_t result[7]={first,(2-s)*other,(s-1)*other,P,D,T,u};
    memcpy(out,result,56);
    return 0;
}
