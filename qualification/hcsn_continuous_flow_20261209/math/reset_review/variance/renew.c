// Same quantile law as reset_review/ten/paths.c. Four independent renewal columns.
#include <math.h>
#include <stdint.h>
static inline double cubic(const double *s,double f){
    double a=s[-2],b=s[0],c=s[2],d=s[4];
    return b+f*((-2.*a-3.*b+6.*c-d)/6.+f*((a-2.*b+c)/2.+f*(-a+3.*b-3.*c+d)/6.));
}
static inline void interpolate(const double *s, int nb, double dx, double r,
                               double f, double *t, double *dt) {
    double b=r*(1.-r);
    const double *h=s+2*nb;
    double A=cubic(s,f),D=cubic(s+1,f);
    double B=cubic(h,f),E=cubic(h+1,f);
    *t=A+(B-A)*r*r*(3.-2.*r)+dx*b*((1.-r)*D-r*E);
    *dt=6.*b*(B-A)/dx+(1.-r)*(1.-3.*r)*D+r*(3.*r-2.)*E;
}
// col=0 means paired paths, col=1 multiplies column means.
// ctl=1 replays a Taylor reference with the same uniforms and no new draws.
int64_t sample(int n,int na,int nb,int col,int ctl,double step,double limit,double tau,
               double c0,double c1,const double *tab,const double *a,const double *u,
               double *output,double *grad) {
    const double dx=.3/(na-1);
    const int anchor=(na-1)/2;
    int64_t tails=0;
    for(int i=0;i<n;i++) {
        const double x=fmax(0.,fmin(na-1.,(a[i]-.2)/dx));
        int j=fmin(na-2.,floor(x));
        const double r=x-j;
        double val=0.,der=0.,vref=0.,dref=0.;
        double buf[4][4]={{0.}};
        for(int m=0;m<4;m++) {
            double pr=1.,dp=0.,qr=1.,dq=0.;
            for(int k=0;k<4;k++) {
                double w=u[16*i+4*m+k];
                double p=(log(w/(1.-w))+limit)/step+2.;
                if(p<1.||p>nb-2.)tails++;
                p=fmin(nb-2.,fmax(1.,p));
                int z=fmin(nb-3.,floor(p));
                double f=p-z,t,dt;
                const double *base=tab+2*((k!=0)*na*nb+z);
                interpolate(base+2*j*nb,nb,dx,r,f,&t,&dt);
                const double e=exp(-.25*(t+(k?tau:0.)));
                if(col) {
                    buf[k][0]+=.25*e;buf[k][1]-=.0625*dt*e;
                } else {
                    dp=(dp-.25*pr*dt)*e;pr*=e;
                    val+=.25*pr;der+=.25*dp;
                }
                if(ctl) {
                    const double *s=base+2*anchor*nb;
                    double t0=cubic(s,f),dt0=cubic(s+1,f);
                    const double e0=exp(-.25*(t0+(k?tau:0.)));
                    if(col) {
                        buf[k][2]+=.25*e0;buf[k][3]-=.0625*dt0*e0;
                    } else {
                        dq=(dq-.25*qr*dt0)*e0;qr*=e0;
                        vref+=.25*qr;dref+=.25*dq;
                    }
                }
            }
        }
        if(col) {
            double p=1.,d=0.,q=1.,c=0.;
            for(int k=0;k<4;k++) {
                d=d*buf[k][0]+p*buf[k][1];p*=buf[k][0];
                val+=p;der+=d;
                if(ctl) {
                    c=c*buf[k][2]+q*buf[k][3];q*=buf[k][2];
                    vref+=q;dref+=c;
                }
            }
        }
        output[i]=ctl?val+(c0-vref)+(a[i]-.35)*(c1-dref):val;
        grad[i]=ctl?der+(c1-dref):der;
    }
    return tails;
}

