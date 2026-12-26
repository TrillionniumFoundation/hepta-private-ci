#include <stdint.h>
#include <string.h>

/* The worker ABI is little-endian. Inputs pair each mask with its complement. */
static const uint16_t edge_weight[256] = {
    5040,720,720,240,720,240,240,144,720,240,240,144,240,144,144,144,
    720,240,240,144,240,144,144,144,240,144,144,144,144,144,144,240,
    720,240,240,144,240,144,144,144,240,144,144,144,144,144,144,240,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    720,240,240,144,240,144,144,144,240,144,144,144,144,144,144,240,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    144,144,144,240,144,240,240,720,144,240,240,720,240,720,720,5040,
    720,240,240,144,240,144,144,144,240,144,144,144,144,144,144,240,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    144,144,144,240,144,240,240,720,144,240,240,720,240,720,720,5040,
    240,144,144,144,144,144,144,240,144,144,144,240,144,240,240,720,
    144,144,144,240,144,240,240,720,144,240,240,720,240,720,720,5040,
    144,144,144,240,144,240,240,720,144,240,240,720,240,720,720,5040,
    144,240,240,720,240,720,720,5040,240,720,720,5040,720,5040,5040,0
};

static const uint16_t paired_weight[128] = {
    0,5760,5760,960,5760,960,960,384,5760,960,960,384,960,384,384,288,
    5760,960,960,384,960,384,384,288,960,384,384,288,384,288,288,384,
    5760,960,960,384,960,384,384,288,960,384,384,288,384,288,288,384,
    960,384,384,288,384,288,288,384,384,288,288,384,288,384,384,960,
    5760,960,960,384,960,384,384,288,960,384,384,288,384,288,288,384,
    960,384,384,288,384,288,288,384,384,288,288,384,288,384,384,960,
    960,384,384,288,384,288,288,384,384,288,288,384,288,384,384,960,
    384,288,288,384,288,384,384,960,288,384,384,960,384,960,960,5760
};

static inline uint64_t load(const uint8_t *p){
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

uint64_t direct(const uint8_t *restrict in,uint64_t n,uint8_t *restrict out,uint64_t len){
    if (n!=1024 || len!=64) return 100;
    uint64_t x[256],a[8]={0};
    for (unsigned m=0;m<128;m++){
        uint64_t pair=load(in+8*m);
        x[m]=pair&UINT32_MAX;
        x[255-m]=pair>>32;
    }
    for (unsigned i=0;i<8;i++){
        unsigned bit=1u<<i;
        for (unsigned start=0;start<256;start+=2*bit){
            for (unsigned m=start;m<start+bit;m++)
                a[i]+=edge_weight[m]*(x[m+bit]-x[m]);
        }
        a[i]*=8;
    }
    memcpy(out,a,64);
    return 0;
}

static inline uint64_t dynamic(unsigned m){
    unsigned a=m-((m>>1)&85);
    unsigned b=((a>>2)&51)+(a&51);
    unsigned k=(b+(b>>4))&15;
    unsigned d=k<8-k?k:8-k;
    return d==1?5760:d==2?960:d==3?384:288;
}

static inline uint64_t reduce(const uint8_t *restrict in,uint64_t n,
                              uint8_t *restrict out,uint64_t len,unsigned table){
    if (n!=1024 || len!=64) return 100;
    uint64_t r[8]={0},first=load(in);
    uint64_t anchor=40320*((first>>32)-(first&UINT32_MAX));
    for (unsigned m=1;m<128;m++){
        uint64_t pair=load(in+8*m);
        uint64_t v=((pair&UINT32_MAX)-(pair>>32))*(table?paired_weight[m]:dynamic(m));
        for (unsigned i=0;i<7;i++) r[i]+=m&(1u<<i)?v:0;
    }
    for (unsigned i=0;i<7;i++) anchor-=r[i];
    for (unsigned i=0;i<8;i++) r[i]=anchor+8*r[i];
    memcpy(out,r,64);
    return 0;
}

uint64_t replay(const uint8_t *restrict in,uint64_t n,uint8_t *restrict out,uint64_t len){
    return reduce(in,n,out,len,0);
}

uint64_t lookup(const uint8_t *restrict in,uint64_t n,uint8_t *restrict out,uint64_t len){
    return reduce(in,n,out,len,1);
}

typedef uint64_t (*action)(const uint8_t*,uint64_t,uint8_t*,uint64_t);
uint64_t drive(action f,const uint8_t *in,uint64_t n,uint8_t *out,uint64_t size,uint64_t count){
    for (uint64_t j=0;j<count;j++){
        uint64_t err=f(in,n,out,size);
        if (err) return err;
    }
    return 0;
}
