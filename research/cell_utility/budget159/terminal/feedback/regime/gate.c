/* The same two-pass receiver as gate.hia. Little-endian host, disjoint buffers. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef uint64_t (*fn)(const unsigned char *,uint64_t,void *,uint64_t);
static inline uint32_t get(const unsigned char *p) {
    uint32_t x;
    memcpy(&x,p,sizeof x);
    return x;
}
static inline uint64_t next(uint64_t old, uint32_t q, uint32_t u, uint64_t cap) {
    uint64_t a=(old*q)/u;
    return a>cap?cap:a;
}
uint64_t gate(const unsigned char *p,uint64_t n,void *buf,uint64_t m) {
    if (n!=2560||m!=112) return 100;
    const uint32_t Q=1u<<20;
    const uint64_t unit=UINT64_C(1)<<24,cap=1000*unit,wide=8*cap;
    uint64_t out[14]={0};
    for (size_t i=0;i<256;i++) {
        const unsigned char *v=p+10*i;
        uint32_t q=get(v+2),u=get(v+6);
        if (v[0]!=i/8||v[1]!=i%8||!q||q>=Q||!u||u>Q) return 101;
    }
    for (size_t i=5;i<14;i++) out[i]=unit;
    uint64_t total=unit*8;
    for (size_t i=0;i<256;i++) {
        const unsigned char *v=p+10*i;
        uint32_t q=get(v+2),u=get(v+6);
        size_t j=i%8;
        uint64_t old=out[6+j],x=next(old,q,u,wide);
        out[6+j]=x;
        out[5]=next(out[5],q,u,cap);
        total=total-old+x;
        if (!out[0]&&out[5]>=cap) out[0]=i+1;
        if (!out[1]&&!j&&x>=cap) out[1]=i+1;
        if (!out[2]&&j==7&&total>=wide) out[2]=i+1;
        if (!out[3]&&x>=wide) out[3]=i+1;
        if (!out[4]&&x>=cap) out[4]=i+1;
    }
    memcpy(buf,out,sizeof out);
    return 0;
}
uint64_t series(fn f,const unsigned char *p,uint64_t count, unsigned char *out,uint64_t repeats) {
    for (uint64_t j=0;j<repeats;j++)
        for (uint64_t i=0;i<count;i++) {
            uint64_t rc=f(p+2560*i,2560,out+112*i,112);
            if (rc) return rc;
        }
    return 0;
}
