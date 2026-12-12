#include <math.h>
#include <stdint.h>
static inline double cubic(double *s,double f){
    double a=s[-2],b=s[0],c=s[2],d=s[4];
    return b+f*((-2.*a-3.*b+6.*c-d)/6.+f*((a-2.*b+c)/2.+f*(-a+3.*b-3.*c+d)/6.));
}
int64_t evaluate(int n,int paths,int k,int na,int nb,double step,double limit,double tau,
                 double *table,double *a,double *u,double *value,double *slope,double *variance){
 int64_t tails=0;
 const double dx=.3/(na-1);
 for(int i=0;i<n;i++){
    double x=fmax(0.,fmin(na-1.,(a[i]-.2)/dx));
    int j=fmin(na-2.,floor(x));
    double r=x-j,b=r*(1.-r);
    double v0=0.,d0=0.,q0=0.;
    for(int m=0;m<paths;m++){
       double t=0.,dt=0.,v=0.,d=0.;
       for(int l=0;l<k;l++){
          double y=u[(i*paths+m)*k+l];
          double p=(log(y/(1.-y))+limit)/step+2.;
          if(p<1.||p>nb-2.)tails++;
          p=fmin(nb-2.,fmax(1.,p));
          int z=fmin(nb-3.,floor(p));
          double f=p-z;
          double *s=table+2*(((l!=0)*na+j)*nb+z);
          double *h=s+2*nb;
          double A=cubic(s,f),D=cubic(s+1,f);
          double B=cubic(h,f),E=cubic(h+1,f);
          t+=A+(B-A)*r*r*(3.-2.*r)+dx*b*((1.-r)*D-r*E)+(l?tau:0.);
          dt+=6.*b*(B-A)/dx+(1.-r)*(1.-3.*r)*D+r*(3.*r-2.)*E;
          double val=exp(-.25*t);
          v+=val;d-=.25*val*dt;
       }
       v0+=v;d0+=d;q0+=v*v;
    }
    value[i]=v0/paths;
    slope[i]=d0/paths;
    variance[i]=paths>1?fmax(0.,(q0-v0*v0/paths)/(paths-1)):0.;
 }
 return tails;
}
