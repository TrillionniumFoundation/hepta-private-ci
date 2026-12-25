/* Independent continuation construction on the analytic extension branch.
   Solve for the contact, never differentiate a training step or use training roots. */
#include <math.h>
#include <stdint.h>
static double gapfun(int arm,double c,double x,double z,double u,double w,double equity,const double*K) {
    double b=K[0],A=K[1],D=K[2],B=K[3],eta=K[4];
    double f=exp(.5*c),f2=f*f,fc=f*f2;
    double main=b*f2,up=D*f2*f2,down=A/fc;
    double v=main+down+up;
    double h=(main-1.5*down+2.*up)/1.5;
    double rho=1.-eta*fc;
    double cost=B-v-rho*h;
    double g=x-c, hit=exp(-1.5*g);
    double R=hit/rho*K[8];
    if(arm==1)R=1.25*hit;
    if(arm==2)R=1.25*(hit+hit*(-expm1(-4.5*g))/3.);
    if(arm==3)R=1.25*(1+1.5*g)*hit;
    double E=K[7]*(equity+h*hit);
    double s=z+u*E-w*R;
    return cost-K[5]-K[6]*.5*(1.+tanh(.5*s));
}
double roots(int arm,int n,const double*K,const double*vector,double*out){
    double err=0.;
    for(int i=0;i<n;i++){
        const double *a=vector+5*i;
        double l=-.0160001,r=-.0039999;
        for(int j=0;j<41;j++){
            double c=.5*(l+r);
            double v=gapfun(arm,c,a[0],a[1],a[2],a[3],a[4],K);
            if(v>0)l=c;else r=c;
        }
        out[i]=.5*(l+r);
        double res=gapfun(arm,out[i],a[0],a[1],a[2],a[3],a[4],K);
        if(!isfinite(res))return -1.;
        if(fabs(res)>err)err=fabs(res);
    }
    return err;
}
