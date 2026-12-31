/* Bounded loops and transport. No floating-point operations. Scalars are HIA calls. */
#include <stdint.h>
#include <stddef.h>
typedef uint64_t U;
typedef U (*four)(U,U,U,U);
typedef U (*two)(U,U);
typedef U (*one)(U);
int run_lanes(const int8_t *x, size_t n, size_t width, U *out, uint8_t *pred,
              four next_b, four next_a, two delta, one sign,
              four old, four linear, four cubic) {
    if(!x||!n||n>4096||width<1||width>128||!out||!pred||
       !next_b||!next_a||!delta||!sign||!old||!linear||!cubic) return 1;
    four heads[3]={old,linear,cubic};
    for(size_t i=0;i<n;i++) for(unsigned m=0;m<2;m++) {
        U b[4],a[4];
        for(int j=0;j<4;j++) b[j]=a[j]=UINT64_C(0x3fe0000000000000);
        for(size_t t=0;t<=width;t++) {
            int v=0;
            if(t<width) {
                v=x[i*width+t];
                if(v!=1&&v!=-1)return 2;
                if(m)v=-v;
            }
            for(unsigned j=0;j<4;j++){
                U b0=b[j],a0=a[j];
                b[j]=next_b(j,v+1,b0,a0);
                a[j]=next_a(j,v+1,b0,a0);
            }
        }
        U f=delta(b[0],b[1]),r=delta(a[0],a[1]),s=delta(b[2],b[3]),t=delta(a[2],a[3]);
        for(int k=0;k<3;k++){
            size_t slot=6*i+3*m+k;
            U z=heads[k](f,r,s,t),positive=sign(z);
            if(positive>1)return 3;
            out[slot]=z;
            pred[slot]=(uint8_t)positive;
        }
    }
    return 0;
}
