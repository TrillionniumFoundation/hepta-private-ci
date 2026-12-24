#include <stddef.h>
#include <stdint.h>
#include <math.h>

/* CPU inference for the fixed, single-layer eight-step population feature map.
   Inputs are [samples,8,channels], outputs [samples,8,2*channels]. */
extern uint64_t stock_q30(uint64_t, uint64_t, uint64_t);

static inline uint64_t quant(double x) {
    return (uint64_t)(x*0x1p30+.5);
}

static inline double field(const double *p, double a, double b) {
    return p[0]*(1-a)*(1-b)+p[1]*a*(1-b)+p[193]*(1-a)*b+p[194]*a*b;
}

int fused(const double *x, size_t n, size_t d, const double *bank, const double *rest,
          const double *base, const double *mix, int hia, double *out) {
    const size_t plane=193*769;
    if (!d || d>4096 || n>SIZE_MAX/(16*d)) return 1;
    for (size_t i=0;i<n;++i) {
        for (size_t col=0; col<2*d; ++col) {
            double b=0, q0=0, q1=0, path[8];
            double w[7]={1}, age[7]={0}, pos[7]={.2}, surv[7]={1};
            size_t live=1;
            for (size_t t=0; t<8; ++t) {
                double drive=x[(i*8+t)*d+col%d]*(col<d?.65:-.65);
                if (!isfinite(drive)) return 2;
                double dt=.1*(1+.7*tanh(drive+4*b));
                double incident=0, call=0, put=0, active=0;
                for (size_t k=0;k<live;++k) {
                    age[k]+=dt;
                    double y=age[k]*256, u=(pos[k]-.05)*640;
                    if (!(u>=0 && u<192 && y>=0 && y<768)) return 3;
                    size_t v=(size_t)y, j=(size_t)u;
                    const double *p=bank+v*193+j;
                    double a=u-j, h=y-v;
                    double next=field(p,a,h);
                    if (hia) {
                        if (!(w[k]>=0 && w[k]<=1 && next>=0 && next<=1+1.e-12)) return 4;
                        uint64_t old=quant(surv[k]), now=quant(next);
                        if (now>old) return 5;
                        uint64_t z=stock_q30(quant(w[k]),old,now);
                        incident+=(double)(z & UINT32_MAX)*0x1p-30;
                        active+=(double)(z >> 32)*0x1p-30;
                    } else {
                        incident+=w[k]*(surv[k]-next);
                        active+=w[k]*next;
                    }
                    surv[k]=next;
                    call+=w[k]*field(p+plane,a,h);
                    put+=w[k]*field(p+2*plane,a,h);
                }
                double R=q0+q1+incident;
                if (hia ? active+R!=1 : fabs(active+R-1)>1.e-12) return 6;
                b=.35*b+.65*.135*tanh(8*(call-rest[0])+6*(put+R-rest[1]));
                path[t]=b-base[t];
                double value=0;
                for (size_t j=0;j<=t;++j) value+=mix[t*8+j]*path[j];
                out[(i*8+t)*(2*d)+col]=value;
                /* The first two release slots are structurally empty. */
                if (t>=2 && t<7) {
                    if (live>=7) return 7;
                    pos[live]=.2-b;
                    w[live]=q0;
                    surv[live]=1;
                    ++live;
                }
                q0=q1;
                q1=incident;
            }
        }
    }
    return 0;
}
