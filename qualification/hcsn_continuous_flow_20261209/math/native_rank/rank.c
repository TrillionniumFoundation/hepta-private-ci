#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <time.h>

typedef struct { double b,D,decay,base,width,e,n,start; } Params;
typedef struct { double k,p,diff; } Eval;
typedef struct { uint64_t fallback,lookups; } Stats;

/* w=exp(c/2), k=K(c)-L. Derivatives are with respect to w. */
static inline Eval at(double w,double A,double H,const Params *t) {
    double w2=w*w,w3=w*w2,w4=w2*w2,w5=w2*w3,w7=w5*w2;
    double z=(t->b*(w5-1)+2*t->D*(w7-1))/1.5;
    double k=t->base+t->decay*z-(2.5*t->b*(w2-1)+3.5*t->D*(w4-1))/1.5;
    double rho=1-t->decay*w3, n=w3/rho;
    double p=1/(1+exp(-(A+H*(t->e*z-t->n*n))));
    double dk=-2*rho*(2.5*t->b*w+7*t->D*w3)/1.5;
    double dz=-n*dk, dn=3*w2/(rho*rho);
    double df=dk-t->width*p*(1-p)*H*(t->e*dz-t->n*dn);
    return (Eval){k,p,df};
}
static inline double newton(double A,double H,const Params *t) {
    double w=t->start;
    for(int n=0;n<8;++n) {
        Eval f=at(w,A,H,t);
        w-=(f.k-t->width*f.p)/f.diff;
    }
    return w;
}
static inline uint8_t exact(const double *a,const double*x,const double*E,const Params*t) {
    double best=INFINITY;
    int id=0;
    for(int j=0;j<10;++j) {
        double w=newton(a[j]+t->e*E[j],exp(-1.5*x[j]),t);
        if(w<best) { best=w; id=j; }
    }
    return (uint8_t)id;
}
static inline uint8_t mid(const double*a,const double*x,const double*E,const Params*t,double tau) {
    double best=-INFINITY;
    int id=0;
    for(int j=0;j<10;++j) {
        double z=a[j]+t->e*E[j]-exp(-1.5*x[j])*tau;
        if (z>best) {best=z;id=j;}
    }
    return (uint8_t)id;
}
static inline uint8_t guarded(const double*a,const double*x,const double*E,const Params*t,
                              const double*L,Stats *s) {
    int id=0;
    double A=a[0]+t->e*E[0], H=exp(-1.5*x[0]);
    for(int j=1;j<10;++j) {
        double B=a[j]+t->e*E[j],G=exp(-1.5*x[j]);
        double da=A-B, dh=H-G, left=da-dh*L[0], right=da-dh*L[4096];
        double margin=fabs(left)<fabs(right)?left:right;
        if (dh!=0 && ((left>=0 && right<=0) || (right>=0 && left<=0))) {
            double pivot=B-G*(da/dh), pos=4096/(1+exp(-pivot));
            if (!isfinite(pos)) {s->fallback++;return exact(a,x,E,t);}
            int k=pos>=4096?4095:(int)pos;
            margin=da-dh*(L[k]+(pos-k)*(L[k+1]-L[k]));
            s->lookups++;
        }
        if (!isfinite(margin) || fabs(margin)<=1e-8) {
            s->fallback++;
            return exact(a,x,E,t);
        }
        if(margin<0) {A=B; H=G; id=j;}
    }
    return (uint8_t)id;
}
void check(int n,const double*a,const double*x,const double*E,const Params*t,double*p,double*r) {
    for(int j=0;j<n*10;++j) {
        double A=a[j]+t->e*E[j],H=exp(-1.5*x[j]);
        Eval f=at(newton(A,H,t),A,H,t);
        p[j]=f.p;r[j]=f.k-t->width*f.p;
    }
}
static inline uint64_t clock_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}
uint64_t block(int method,int n,int reps,const double*a,const double*x,const double*E,
               const Params*t,const double*L,uint8_t*out,Stats*s) {
    s->lookups=s->fallback=0;
    uint64_t start=clock_ns();
    for(int rep=0;rep<reps;++rep) {
        if (method==0) {
            for(int i=0;i<n;++i) out[i]=exact(a+10*i,x+10*i,E+10*i,t);
        } else if(method==1) {
            for(int i=0;i<n;++i) out[i]=guarded(a+10*i,x+10*i,E+10*i,t,L,s);
        } else {
            for(int i=0;i<n;++i) out[i]=mid(a+10*i,x+10*i,E+10*i,t,L[2048]);
        }
        __asm__ volatile("" : : "r"(out) : "memory");
    }
    return clock_ns()-start;
}
