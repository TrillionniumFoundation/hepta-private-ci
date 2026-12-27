#include <stdint.h>
#include <string.h>

uint64_t f0(const unsigned char *in, uint64_t size, unsigned char *out, uint64_t room,
            unsigned char *scratch, uint64_t available) {
    (void)scratch;
    (void)available;
    if (size!=12 || room<8) return 102;
    uint16_t qu,qn;
    uint32_t price;
    memcpy(&qu,in+4,2);
    memcpy(&qn,in+6,2);
    memcpy(&price,in+8,4);
    uint64_t r=in[0],k=in[1],s=in[2],mode=in[3],u=qu,n=qn,f=price;
    const uint64_t d=4096,dd=d*d;
    if (!r || r>8 || k<2 || k>3 || !s || s>16 || mode>2 ||
        u+n>d || (k==2 && n) || f>2*dd) return 100;
    uint64_t z=(16*f+s-1)/s;
    if (z>2*dd) return 1;
    uint64_t c=d-u-n,sum=dd+u*u+n*n+c*c,w=0;
    if (r==1) {
        uint64_t j=u>n?u:n;
        if (j<c) j=c;
        if (sum<=2*d*j+z) return 1;
    } else {
        uint64_t t=r-1,y=2*t*k,m=y*d*u;
        uint64_t a=mode?f:z;
        uint64_t h=mode==0?16:mode==1?s:r*s>16*t?r*s-16*t:0;
        uint64_t combined=h*(sum-2*d*u)/16+t*z;
        if (combined<=r*a) return 1;
        w=(k-1)*(combined-r*a);
        if (w>m) w=m;
        if (k*w*(2*m-w)<=(k-1)*z*y*y*dd) return 1;
    }
    memcpy(out,&w,8);
    return 0;
}
