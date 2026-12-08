/* Formula-preserving scalar CPU kernels; no fast-math, SIMD reduction,
 * state truncation, changed reset smoothing, or hidden threading. */
#include <math.h>
#include <stddef.h>
#include <stdlib.h>

int hcsn_bernoulli(size_t count, const double *z, double *value, double *derivative) {
    for (size_t i=0; i<count; ++i) {
        const double q=z[i];
        if (!isfinite(q)) return 1;
        double v,d;
        if (fabs(q)<1e-3) {
            const double x2=q*q, x3=x2*q, x4=x2*x2, x5=x4*q, x6=x3*x3;
            v=1-q/2+x2/12-x4/720+x6/30240;
            d=-.5+q/6-x3/180+x5/5040;
        } else if (q>=50) {
            const double e=exp(-q), a=1-e;
            v=q*e/a;d=e*(1-e-q)/(a*a);
        } else if (q<=-50) {
            const double x=-q, e=exp(-x), a=1-e;
            v=x*e/a+x;d=-e*(1-e-x)/(a*a)-1;
        } else {
            const double em=expm1(q);
            v=q/em;d=(em-q*(em+1))/(em*em);
        }
        if (!isfinite(v) || !isfinite(d) || v<0) return 2;
        value[i]=v;derivative[i]=d;
    }
    return 0;
}

int hcsn_reset(size_t rows, size_t cells, double upper, double reset,
               double width_cells, const double *boundary,
               double *source, double *source_b) {
    const double h=1./(double)cells, width=width_cells*h, width2=width*width;
    for (size_t row=0; row<rows; ++row) {
        const double gap=upper-boundary[row], center=(reset-boundary[row])/gap;
        double largest=-INFINITY;
        for (size_t j=0; j<cells; ++j) {
            const double displacement=((double)j+.5)*h-center;
            const double ratio=displacement/width, score=-.5*ratio*ratio;
            source[row*cells+j]=score;
            if (score>largest) largest=score;
        }
        double sum=0.;
        for (size_t j=0; j<cells; ++j) {
            const size_t k=row*cells+j;
            source[k]=exp(source[k]-largest);sum+=source[k];
        }
        double average=0.;
        for (size_t j=0; j<cells; ++j) {
            const size_t k=row*cells+j;
            source[k]/=sum;
            const double score_x=(((double)j+.5)*h-center)/width2;
            source_b[k]=score_x;average+=source[k]*score_x;
        }
        const double center_b=-(upper-reset)/(gap*gap);
        for (size_t j=0; j<cells; ++j) {
            const size_t k=row*cells+j;
            source_b[k]=source[k]*(source_b[k]-average)*center_b;
        }
    }
    return 0;
}

int hcsn_thomas(size_t rows, size_t cells, int transpose,
                const double *lower0, const double *diagonal, const double *upper0,
                const double *rhs, double *answer) {
    const double *lower=transpose?upper0:lower0;
    const double *upper=transpose?lower0:upper0;
    double *c=(double *)malloc((cells-1)*sizeof(double));
    if (!c) return 3;
    for (size_t row=0; row<rows; ++row) {
        const size_t base=row*cells, edge=row*(cells-1);
        double pivot=diagonal[base];
        if (!(pivot>0) || !isfinite(pivot)) { free(c); return 1; }
        c[0]=upper[edge]/pivot;answer[base]=rhs[base]/pivot;
        for (size_t j=1; j<cells; ++j) {
            pivot=diagonal[base+j]-lower[edge+j-1]*c[j-1];
            if (!(pivot>0) || !isfinite(pivot)) { free(c); return 2; }
            if (j<cells-1) c[j]=upper[edge+j]/pivot;
            answer[base+j]=(rhs[base+j]-lower[edge+j-1]*answer[base+j-1])/pivot;
        }
        for (size_t j=cells-1; j>0; --j)
            answer[base+j-1]-=c[j-1]*answer[base+j];
    }
    free(c);return 0;
}
