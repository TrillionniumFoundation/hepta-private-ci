/* f64, piecewise clamped HX cell. All derivatives are with respect to
   actual input projections and normalized feedback gains. */
#include <math.h>
#include <stddef.h>
static const double b=124.78092455642847, D=157.1181169481838, K0=22.082536520544306;
static const double L=23.088991992716107, range=3.073292719238651;
static const double Cmid=-.010038476333731134;
static inline double logistic(double x){return 1./(1.+exp(-x));}
static inline double sq(double x){return x*x;}
typedef struct{double E,N,Ec,Nc,K,Kc;} Fields;
static inline Fields value(double c,double h,double e0){
    const double se=3./(range*7.105173036860523),sn=3./(range*2.899531681072154);
    const double T=exp(-.309375);
    double x=exp(.5*c),x2=x*x,x3=x*x2,x4=x2*x2;
    double rho=1.-T*x3;
    double Z=(b*(x4*x-1.)+2.*D*(x4*x3-1.))/1.5;
    double K=K0+(-2.5*b*(x2-1.)-3.5*D*(x4-1.))/1.5+T*Z;
    double Kc=-rho*(2.5*b*x2+7.*D*x4)/1.5;
    double E=se*(e0+h*Z),N=-sn*h*x3/rho;
    return (Fields){E,N,se*N*Kc/sn,N*1.5/rho,K,Kc};
}
static inline double cdf(double x){return .5*erfc(-.7071067811865475244*x);}
double runstep(int rows,int width,int mode,const double *proj,const double *gain,
               const double *tab,double *out){
    double err=0.;
    const double se=3./(range*7.105173036860523);
    for(int i=0;i<rows;i++)for(int j=0;j<width;j++){
        int k=i*width+j;
        double z=proj[2*i*width+j],v=logistic(proj[2*i*width+width+j]);
        double *a=out+10*k;
        double x=.03+.1*v,xq=.1*v*(1.-v);
        double u=(mode==3 || mode==5)?0.:gain[j];
        double w=(mode==4 || mode==5)?0.:gain[j+width];
        if(mode==6){
            double y=tanh(.5*z);
            a[0]=y; a[1]=1.-v;
            a[2]=.5*(1.-y*y); a[3]=a[4]=a[5]=0.;
            a[6]=0.; a[7]=-v*(1.-v); a[8]=a[9]=0.;
            continue;
        }
        double index=v*1024.;
        int r=(int)index;
        if(r>1023)r=1023;
        double f=index-r;
        const double *t=tab+2*r;
        // Cubic Hermite interpolation, x derivatives scaled by grid spacing.
        double A=t[1],B=3.*(t[2]-t[0])-2.*A-t[3],C=2.*(t[0]-t[2])+A+t[3];
        double e0=t[0]+f*(A+f*(B+f*C)),ex=10240.*(A+f*(2.*B+3.*C*f));
        double h=exp(-1.5*x);
        double c=Cmid;
        Fields constant=value(c,h,e0),field=constant,force=constant;
        double p=0.,den=0.,res=0.;
        for(int iter=0;iter<8;iter++){
            if(iter)field=value(c,h,e0);
            force=mode==2?constant:field;
            p=logistic(z+u*force.E+w*force.N);
            den=field.Kc-(mode==2?0.:range*p*(1.-p)*(u*force.Ec+w*force.Nc));
            res=field.K-L-range*p;
            if(fabs(res)<3e-12 || iter==7)break;
            c-=res/den;
        }
        if(!(den<0.) || !isfinite(res) || c<-.016000001 || c>-.003999999)return -1.;
        if(fabs(res)>err)err=fabs(res);
        double cz=range*p*(1.-p)/den;
        double cx=cz*(u*(se*ex-1.5*(force.E-se*e0))-1.5*w*force.N);
        double gap=x-c,vol=.25*sqrt(.1),aa=(-gap+.1/64.)/vol,bb=(-gap-.1/64.)/vol;
        double ref=exp(.5*gap)*cdf(bb);
        double F=cdf(aa)+ref;
        double dF=.5*ref-2.*exp(-.5*aa*aa)/(2.5066282746310005*vol);
        a[0]=(-.010-c)/.006; a[1]=F;
        double dc[4]={cz,cx*xq,mode==3||mode==5?0.:cz*force.E,mode==4||mode==5?0.:cz*force.N};
        for(int l=0;l<4;l++){
            a[2+l]=-dc[l]/.006;
            a[6+l]=dF*((l==1?xq:0.)-dc[l]);
        }
    }
    return err;
}
