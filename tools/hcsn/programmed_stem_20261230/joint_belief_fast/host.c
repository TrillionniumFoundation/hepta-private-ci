/* Host-only frozen F64 feature scan and a generic serial HIA dispatcher. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>

typedef uint64_t (*entry)(const void*, size_t,const void*,size_t,void*,size_t);

int dispatch(entry f, const void *packet, size_t size, const char *data, size_t stride,
             char *out, size_t count) {
    if (!f || !count || count>16384 || (stride!=560 && stride!=816 && stride!=1072)) return 1;
    for (size_t i=0; i<count; ++i)
        if (f(packet,size,data+stride*i,stride,out+416*i,416)) return 2;
    return 0;
}

int project(const int8_t *x, size_t count, size_t n, const double *rates, double *result) {
    if (!count || count>16384 || (n!=64 && n!=96 && n!=128)) return 1;
    for (size_t t=0; t<count; ++t) {
        double b[4]={.5,.5,.5,.5}, a[4]={.5,.5,.5,.5};
        for (size_t i=0; i<=n; ++i) {
            int token=(i<n)?x[t*n+i]:0;
            if (i<n && token!=-1 && token!=1) return 2;
            const double *k=rates+(token+1)*20;
            for (size_t j=0; j<4; ++j) {
                b[j]=k[j]*b[j]+k[4+j]*a[j]+k[8+j];
                a[j]=k[12+j]*a[j]+k[16+j];
            }
        }
        double *r=result+24*t;
        r[0]=b[0]-b[1]; r[1]=a[0]-a[1];
        r[2]=b[2]-b[3]; r[3]=a[2]-a[3];
        int col=4;
        for (size_t i=0; i<4; ++i)
            for (size_t j=i; j<4; ++j)
                for (size_t k=j; k<4; ++k)
                    r[col++]=(r[i]*r[j])*r[k];
    }
    return 0;
}

/* Match the legacy input words, including the unused Q10 representation. */
int prepare_input(const int8_t *x,size_t count,size_t n,const double *h,uint64_t *out) {
    if (!count || count>16384 || (n!=64 && n!=96 && n!=128)) return 1;
    for (size_t t=0; t<count; ++t) {
        uint64_t *p=out+t*(n+6);
        for (size_t j=0; j<2; ++j) {
            double z=h[t*24+4*j];
            if (!(fabs(z)<=1.0)) return 2;
            p[j]=(z<0);
            p[2+j]=(uint64_t)nearbyint(fabs(z)*0x1p28);
            p[4+j]=(uint64_t)nearbyint(fabs(z)*0x1p10);
        }
        for (size_t i=0; i<n; ++i) p[6+i]=(x[t*n+i]>0);
    }
    return 0;
}

/* Matched single-thread F64 control. Output both signed and unsigned masses.
   Reproduce the 12-wide pairwise NumPy sum with a serial tail. */
int double_control(const int8_t *x,size_t count,size_t n,const double *theta,double *out){
    if (!count || count>16384 || (n!=64 && n!=96 && n!=128)) return 1;
    for (size_t row=0; row<count; ++row) {
        double a[12],b[12],z[12];
        for (size_t i=0; i<12; ++i) a[i]=b[i]=1.0/24.0;
        for (size_t t=0; t<n; ++t) {
            int pos=(x[row*n+t]>0);
            for (size_t i=0; i<12; ++i) {
                double p=theta[2*i],d=theta[2*i+1];
                double u=((1-d)*a[i]+d*b[i])*(pos?p:1-p);
                double v=((1-d)*b[i]+d*a[i])*(pos?1-p:p);
                a[i]=u;
                b[i]=v;
                z[i]=u+v;
            }
            double total=((z[0]+z[1])+(z[2]+z[3]))+((z[4]+z[5])+(z[6]+z[7]));
            for (size_t i=8; i<12; ++i) total+=z[i];
            for (size_t i=0; i<12; ++i) {
                a[i]/=total;
                b[i]/=total;
            }
        }
        for (size_t j=0; j<12; ++j) {
            out[24*row+j]=a[j]+b[j];
            out[24*row+12+j]=a[j]-b[j];
        }
    }
    return 0;
}
