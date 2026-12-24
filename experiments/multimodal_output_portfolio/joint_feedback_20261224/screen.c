/* Inputs validated by preview.py. Only invoked through the typed local harness. */
#include <stdint.h>
#include <math.h>
#include <float.h>

static double score(const float *w, const float *x, float bias) {
    double value=(double)bias;
    for (int j=0;j<16;j++) value+=(double)w[j]*(double)x[j];
    return value;
}

/* Returns -1 for ambiguous arithmetic, -2 for missing EOS; both require exact fallback. */
int screen(const float *w, const float *b, const float *old, const int64_t *top,
           const float *h, const float *x, const double *norm, const double *bias,
           int prune, uint8_t *result, uint32_t *stats) {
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
        const int base=pos*257;
        const int pivot=base+(int)top[pos];
        const double err=64.0*0x1p-24*(1.0+bias[pos]+norm[pos]*fmax(p,r));
        const double drift=norm[pos]*d*(1.0+1e-10)+1e-10;
        double best=score(w+16*pivot,x,b[pivot]),second=-DBL_MAX;
        int winner=pivot;
        stats[0]++;
        for (int j=base;j<base+257;j++) {
            if (j==pivot) continue;
            if (prune && (double)old[j]+drift+3.*err<best) {
                stats[1]++;
                continue;
            }
            double v=score(w+16*j,x,b[j]);
            stats[0]++;
            if (v>best) {
                second=best;
                best=v;
                winner=j;
            } else if (v>second) second=v;
        }
        if (best-second<=3.*err) return -1;
        if (winner==base+256) return pos;
        result[pos]=(uint8_t)(winner-base);
    }
    return -2;
}
