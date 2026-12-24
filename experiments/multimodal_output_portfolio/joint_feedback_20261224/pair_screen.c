/* One typed call for both signs. The comparison is rounded outwards in float. */
#include <emmintrin.h>
#include "screen.c"

static int branch(const float *w,const float *b,const float *old,const int64_t *top,
                  const float *h,const float *x,const double *norm,const double *bias,
                  uint8_t *out,uint32_t *stats) {
    double d=0.,p=0.,r=0.;
    for (int j=0;j<16;j++) {
        double u=(double)h[j],v=(double)x[j];
        d+=(u-v)*(u-v);
        p+=u*u;
        r+=v*v;
    }
    d=sqrt(d); p=sqrt(p); r=sqrt(r);
    stats[0]=0; stats[1]=0;
    for (int pos=0;pos<64;pos++) {
        const int base=pos*257, pivot=base+(int)top[pos];
        const double err=64.0*0x1p-24*(1.+bias[pos]+norm[pos]*fmax(p,r));
        const double drift=norm[pos]*d*(1.+1e-10)+1e-10;
        double best=score(w+16*pivot,x,b[pivot]),second=-DBL_MAX;
        const float cutoff=nextafterf((float)(best-drift-3.*err),-INFINITY);
        const __m128 limit=_mm_set1_ps(cutoff);
        int winner=pivot;
        uint32_t used=1;
        for (int j=base;j<base+257;j+=4) {
            int hits= j==base+256 ? old[j]>=cutoff :
                _mm_movemask_ps(_mm_cmpge_ps(_mm_loadu_ps(old+j),limit));
            while (hits) {
                const int k=j+__builtin_ctz((unsigned)hits);
                hits &= hits-1;
                if (k==pivot) continue;
                const double z=score(w+16*k,x,b[k]);
                used++;
                if (z>best) {
                    second=best;
                    best=z;
                    winner=k;
                } else if (z>second) second=z;
            }
        }
        stats[0]+=used;
        stats[1]+=257-used;
        if (best-second<=3.*err) return -1;
        if (winner==base+256) return pos;
        out[pos]=(uint8_t)(winner-base);
    }
    return -2;
}

void pair_screen(const float *w,const float *b,const float *old,const int64_t *top,
                 const float *h,const float *pair,const double *norm,const double *bias,
                 uint8_t *out,uint32_t *stats,int32_t *lengths) {
    for (int i=0;i<2;i++)
        lengths[i]=branch(w,b,old,top,h,pair+16*i,norm,bias,out+64*i,stats+2*i);
}
