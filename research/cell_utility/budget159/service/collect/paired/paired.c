#include <stdint.h>
#include <string.h>

typedef uint64_t (*call_t)(const unsigned char *, uint64_t, unsigned char *, uint64_t);

static const int64_t w[4][3]={
    {-27366108,3299502,33052644},
    {370659281,-52673833,-801424404},
    {3337449,-22815276,-49670376},
    {-63270639,363732556,662012174}
};

static int hit(unsigned k, const uint32_t *src) {
    int64_t total=0;
    for (unsigned i=0; i<3; ++i) total+=w[k][i]*src[i];
    return total>=INT64_C(10373491182);
}

uint64_t paired(const unsigned char *src, uint64_t n, unsigned char *out, uint64_t m) {
    uint32_t r[5], answer[2];
    if(n!=sizeof r || m!=sizeof answer) return 100;
    memcpy(r,src,sizeof r);
    uint64_t total=(uint64_t)r[0]+r[1]+r[2];
    if (!total || total>229035 || r[3]>2 || r[4]>2) return 101;
    for (unsigned j=0;j<2;++j) {
        answer[j]=r[3+j];
        if (answer[j]==1)
            answer[j]=hit(2*j,r) ? 2u : hit(2*j+1,r) ? 0u : 1u;
    }
    memcpy(out,answer,sizeof answer);
    return 0;
}

uint64_t series(call_t f, const unsigned char *records, uint64_t n, uint64_t times) {
    unsigned char out[8];
    for (uint64_t j=0;j<times;++j)
        for (uint64_t i=0;i<n;++i) {
            const unsigned char *p=records+28*i;
            if (f(p,20,out,8) || memcmp(out,p+20,8)) return i+1;
        }
    return 0;
}
