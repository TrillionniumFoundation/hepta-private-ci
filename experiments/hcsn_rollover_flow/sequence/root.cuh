// Real-valued dynamics evaluated in binary64. Both variants share the stitched table.
struct CellEval {double c,r,dc,dr;};
__device__ CellEval model(double s,const double *tab){
    double t=(s+.05+8.)*256;
    if(!(t>=0. && t<=4096.))return {NAN,NAN,NAN,NAN};
    int i=min(int(t),4095);
    const double* v=tab+8*i;
    double x=t-i;
    double k=v[0]+x*(v[1]+x*(v[2]+x*v[3]));
    double r=v[4]+x*(v[5]+x*(v[6]+x*v[7]));
    return {s*k,1.5*r,k+s*256*(v[1]+x*(2*v[2]+3*x*v[3])),
            384*(v[5]+x*(2*v[6]+3*x*v[7]))};
}
struct Mid {double s,h;};
__device__ Mid root(double s,double h,double d,double e,double r,double u,const double* tab){
    double x=s,lo=-8.05,hi=7.95;
    for(int k=0;k<60;k++){
        auto y=model(x,tab);
        double term=(r*y.r-h)/(1+.5*e);
        double gap=x-s+.5*d*(y.c+term-u);
        if(fabs(gap)<3.e-14)return {x,h+.5*e*term};
        if(gap>0)hi=x;else lo=x;
        double n=x-gap/(1+.5*d*(y.dc+r*y.dr/(1+.5*e)));
        x=(k<10&&n>lo&&n<hi)?n:(lo+hi)/2;
    }
    return {NAN,NAN};
}
template<bool REV> __global__ void recurrent(int m,F x,F raw,F z,F y,F g,F dx,F pars,F dp){
    const double *tab=(const double*)raw;
    Mid *path=(Mid*)z;
    int i=blockIdx.x*blockDim.x+threadIdx.x,b=i/D,d=i%D;
    double l=1/(1+exp(-double(pars[d]))),qg=1/(1+exp(-double(pars[D+d])));
    bool bank=d%8==0;
    double dt=bank?.45:.15+.6*l,rho=bank?1.:2*qg,ep=.0135;
    const double r0=model(0,tab).r;
    bool implicit=(m==8)^(edit==13);
    double s=0,h=r0*rho,ds=0,dh=0,ddt=0,damp=0;
    for(int j=0;j<T;j++){
        int t=REV?T-1-j:j,time=b*T+t,idx=time*D+d,base=time*3*D+d;
        double q=tanh(double(x[base])+(t?x[base-2*D]:0.f));
        double gate=1.+tanh(double(x[base+2*D])),u=.55*q*gate;
        Mid out;
        if(REV){
            out=path[idx];
            s=t?path[idx-D].s:0;
            h=t?path[idx-D].h:r0*rho;
        }
        double adj=REV?ds+exp(out.s)*g[idx]:0,drive=0;
        if(implicit){
            if(!REV){
                auto v=root(s,h,dt,ep,rho,u,tab);
                s=2*v.s-s;h=2*v.h-h;
            }else{
                auto v=model(.5*(s+out.s),tab);
                double a=.5*dt,beta=.5*ep;
                double det=(1+beta)*(1+a*v.dc)+a*rho*v.dr;
                double qs=((1+beta)*adj+beta*rho*v.dr*dh)/det;
                double qh=(a*adj+(1+a*(v.dc+rho*v.dr))*dh)/det;
                drive=dt*qs;
                ddt+=qs*(u-v.c-rho*v.r+.5*(h+out.h));
                damp+=v.r*(ep*qh-drive);
                ds=2*qs-adj;dh=2*qh-dh;
            }
        }else{
            auto p=model(s,tab);
            double f=u-p.c-rho*p.r+h;
            double sm=s+.5*dt*f,hm=h+.5*ep*(rho*p.r-h);
            auto v=model(sm,tab);
            double fm=u-v.c-rho*v.r+hm;
            if(!REV){s+=dt*fm;h+=ep*(rho*v.r-hm);}
            else{
                double w=dt*adj-ep*dh,bar=-dt*adj*v.dc-w*rho*v.dr;
                double q0=.5*dt*bar-.5*ep*w;
                drive=dt*(adj+.5*bar);
                ddt+=adj*fm+.5*bar*f;
                damp-=w*v.r+q0*p.r;
                ds=adj+bar*(1-.5*dt*p.dc)-q0*rho*p.dr;
                dh+=w+q0;
            }
        }
        if(!REV){path[idx]={s,h};y[idx]=expm1(s);}
        else{
            float du=drive*.55*gate*(1-q*q);
            dx[base]=du;
            if(t==T-1)dx[base+D]=0;
            if(t)dx[base-2*D]=du;
            dx[base+2*D]=drive*.55*q*gate*(2.-gate);
        }
    }
    if(REV&&!bank){
        damp+=dh*r0;
        atomicAdd(dp+d,float(ddt*.6*l*(1-l)));
        atomicAdd(dp+D+d,float(damp*2.*qg*(1.-qg)));
    }
}
