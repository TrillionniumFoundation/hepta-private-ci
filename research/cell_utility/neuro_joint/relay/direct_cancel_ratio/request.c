#include <stdint.h>
#include <string.h>

static int greater(uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    for (;;) {
        uint64_t q=a/b, t=c/d;
        if (q!=t) return q>t;
        uint64_t x=a-q*b,y=c-t*d;
        if (!x || !y) return x>y;
        a=d; d=x; c=b; b=y;
    }
}

uint64_t f0(const unsigned char *in, uint64_t size, unsigned char *out, uint64_t room,
            unsigned char *scratch, uint64_t available) {
    (void)scratch;
    (void)available;
    if (size!=40 || room<16) return 102;
    uint32_t data[10];
    memcpy(data,in,sizeof data);
    uint64_t r=data[0],k=data[1],b=data[2],u=data[3],n=data[4],c=data[5];
    uint64_t l=data[6],a=data[7],z=data[8],h=data[9];
    if (!r || r>8 || k<2 || k>3 || !b || u+n+c!=b || (k==2 && n) ||
        !l || h>l || a>z || z>2*l) return 100;
    uint64_t t=r-1, y=2*k*(t?t:1),bb=b*b;
    if (bb>UINT64_MAX/(2*y*l)) return 103;
    uint64_t sum=bb+u*u+n*n+c*c,w=0,v=1;
    if (r==1) {
        uint64_t top=u>n?u:n;
        if (top<c) top=c;
        if (l*(sum-2*b*top)<=z*bb) return 1;
    } else {
        uint64_t pos=h*(sum-2*b*u)+t*z*bb,neg=r*a*bb;
        if (pos<=neg) return 1;
        v=y*l*bb;
        uint64_t m=y*l*b*u;
        w=(k-1)*(pos-neg);
        if (w>m) w=m;
        if (!w || !greater(w,v,2*(k-1)*t*z*bb,2*m-w)) return 1;
    }
    memcpy(out,&w,8);
    memcpy(out+8,&v,8);
    return 0;
}
