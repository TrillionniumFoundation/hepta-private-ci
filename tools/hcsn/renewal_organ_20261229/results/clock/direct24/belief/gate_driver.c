/* Bounded loops and transport. No floating-point operations. Scalars are HIA calls. */
#include <stdint.h>
#include <stddef.h>
typedef uint64_t U;
typedef U (*four)(U,U,U,U);
typedef U (*three)(U,U,U);
typedef U (*two)(U,U);
typedef U (*one)(U);
int run_lanes(const int8_t *x, size_t n, size_t width, U *out, uint8_t *pred,
              four next_b, four next_a, two delta, one sign,
              four old, four partial, three inc0, three dec0, three inc1, three dec1,
              four norm, four scaled, four admit, four choose, two sum, three mux) {
    if(!x||!n||n>4096||width<1||width>128||!out||!pred||
       !next_b||!next_a||!delta||!sign||!old||!partial||!inc0||!dec0||!inc1||!dec1||!norm||!scaled||!admit||!choose||!sum||!mux) return 1;

    for(size_t i=0;i<n;i++) for(unsigned m=0;m<2;m++) {
        U b[4],a[4];
        U p=UINT64_C(0x3ff0000000000000),q=p,h=p,k=p;
        for(int j=0;j<4;j++) b[j]=a[j]=UINT64_C(0x3fe0000000000000);
        for(size_t t=0;t<=width;t++) {
            int v=0;
            if(t<width) {
                v=x[i*width+t];
                if(v!=1&&v!=-1)return 2;
                if(m)v=-v;
                U up=p,uq=q,uh=h,uk=k,sign=(U)(v>0);
                p=inc0(sign,up,uq);q=dec0(sign,up,uq);
                h=inc1(sign,uh,uk);k=dec1(sign,uh,uk);
            }
            for(unsigned j=0;j<4;j++){
                U b0=b[j],a0=a[j];
                b[j]=next_b(j,v+1,b0,a0);
                a[j]=next_a(j,v+1,b0,a0);
            }
        }
        U f=delta(b[0],b[1]),r=delta(a[0],a[1]),s=delta(b[2],b[3]),t=delta(a[2],a[3]);
        U o=old(f,r,s,t),base=partial(f,r,s,t);
        U d0=delta(p,q),d1=delta(h,k),z=norm(p,q,h,k);
        U v=scaled(base,z,d0,d1);
        U narrow=admit(o,v,d0,z),use=choose(narrow,sum(d0,d1),z,1);
        U y=mux(use,v,o);
        size_t pos=6*i+3*m;
        out[pos]=o;out[pos+1]=y;out[pos+2]=z;
        pred[pos]=sign(o);pred[pos+1]=sign(y);pred[pos+2]=use;
    }
    return 0;
}
