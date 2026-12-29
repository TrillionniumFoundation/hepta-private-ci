/* Independent sequential oracle. Binary64 and a little-endian x86-64 host. */
#include <stdint.h>
#include <string.h>
#include <float.h>

_Static_assert(sizeof(double)==8 && DBL_MANT_DIG==53, "binary64");

static uint64_t read_u64(const unsigned char *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

static double read_probability(const unsigned char *p) {
    double x;
    memcpy(&x,p,8);
    return x;
}

uint64_t f0(const unsigned char *src, uint64_t len, unsigned char *dst,
            uint64_t space, unsigned char *work, uint64_t temp) {
    (void)work;
    (void)temp;
    if (len<8) return 1;
    const uint64_t n=read_u64(src);
    if (!n || n>16384 || len!=8+64*n || space<8*n) return 1;
    src+=8;
    for (uint64_t j=0;j<n;++j) {
        const unsigned char *row=src+64*j;
        const uint64_t reset=read_u64(row);
        if (reset>1 || (!j && !reset)) return 2;
        for (unsigned int i=1;i<=7;++i) {
            const double p=read_probability(row+8*i);
            if (!(p>=0x1p-500 && p<=1.)) return 2;
        }
    }
    double weights[7]={0.};
    for (uint64_t j=0;j<n;++j) {
        const unsigned char *row=src+64*j;
        const uint64_t reset=read_u64(row);
        double mass[7],sum=0.;
        for (unsigned int i=0;i<7;++i) {
            const double old=reset ? (1./7.) : weights[i];
            mass[i]=old*read_probability(row+8*(i+1));
            sum+=mass[i];
        }
        memcpy(dst+8*j,&sum,8);
        for (unsigned int i=0;i<7;++i)
            weights[i]=(63./64.)*mass[i]/sum+(1./448.);
    }
    return 0;
}
