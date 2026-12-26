// The reference implementation is compiled unchanged into this translation unit.
// Its local midpoint, true-debt interpolation and pullback are shared exactly.
#include "../population/queue.cc"

namespace {
constexpr int width=16;
double push(const Direction &g,double dx,double w,double du,const double *dth){
    double z=g.input*du;
    for(int k=0;k<6;k++)z+=g.param[k]*dth[k];
    return g.x*dx+w*z;
}

// Interval expressions below are mathematical enclosures in real arithmetic.
// Numerical diagnostics use double precision, not a machine-verified interval library.
struct R {
    double l,h;
    R(double v=0.):l(v),h(v){}
    R(double a,double b):l(a),h(b){}
};
R operator+(R a,R b){return R(a.l+b.l,a.h+b.h);}
R operator-(R a,R b){return R(a.l-b.h,a.h-b.l);}
R operator*(R a,R b){
    double x=a.l*b.l,y=a.l*b.h,z=a.h*b.l,w=a.h*b.h;
    return R(std::min(std::min(x,y),std::min(z,w)),std::max(std::max(x,y),std::max(z,w)));
}
R hull(R a,double b){return R(std::min(a.l,b),std::max(a.h,b));}
R mix(R f,R s,R p){
    auto m=[](double a,double b,double q){return b+q*(a-b);};
    return R(std::min(m(f.l,s.l,p.l),m(f.l,s.l,p.h)),
             std::max(m(f.h,s.h,p.l),m(f.h,s.h,p.h)));
}
struct Envelope {
    R x=rest,dx;
    void step(const Model &m,double input,double di,const double *dth,
              bool merge,double fresh,double dfresh,double *a){
        const auto &th=m.theta;
        Cell l=m.step(x.l,input,m.dt),u=m.step(x.h,input,m.dt);
        R p(u.prob,l.prob);
        a[9]=p.l;a[10]=p.h;a[14]=x.h-x.l;a[15]=dx.h-dx.l;
        // A bounded second derivative yields slope intervals from both endpoints.
        auto slope=[](double l,double r,double d,double lips,double low,double high){
            double rad=.5*lips*d,mid=.5*(l+r);
            return R(std::max(low,std::min(mid-rad,std::min(l,r))),
                     std::min(high,std::max(mid+rad,std::max(l,r))));
        };
        auto field=[&](State lt,State rt,double diam,double fl,double fr,R &gain,R &direct,R &dp){
            R c(lt.c,rt.c),pval(rt.p,lt.p);
            R dc=slope(lt.dc,rt.dc,diam,4.,0.,.80);
            dp=slope(lt.dp,rt.dp,diam,12.,-1.61,0.);
            gain=R(1.)+th[2]*dc+th[3]*dp;
            direct=R(-rest*(th[1]*di+dth[1]*input))-dth[2]*(c-R(m.ref.c))
                  -dth[3]*(pval-R(m.ref.p))-(dth[0]/th[0])*R(fr,fl);
        };
        double h=l.step;
        double zl=x.l+.5*h*l.force0,zh=x.h+.5*h*u.force0;
        R l0,lm,b0,bm,dp;
        field(l.start,u.start,x.h-x.l,l.force0,u.force0,l0,b0,dp);
        field(l.mid,u.mid,zh-zl,l.force1,u.force1,lm,bm,dp);
        R inner=R(1.)-.5*h*l0;
        R dz=inner*dx+.5*h*b0;
        R dy=(R(1.)-h*lm*inner)*dx+h*(bm-.5*h*lm*b0);
        R rate(std::pow(u.mid.p,127),std::pow(l.mid.p,127));
        R dprob=(R(1.)-p)*m.dt*(R(dth[5])+dth[4]*R(u.rate_threshold,l.rate_threshold)
                    +(128*th[4])*rate*dp*dz);
        a[11]=dprob.l;a[12]=dprob.h;
        x=R(l.out,u.out);dx=dy;
        if(merge){ x=hull(x,fresh); dx=hull(dx,dfresh); }
    }
};
struct Young{
    double x=rest,w=0.,dx=0.,dw=0.;
};
}

extern "C" int reduce_queue(const double *tab,const double *th,double dt,
    const double *input,int n,int K,const double *dth,const double *di,
    int tangent,int certificate,double *trace){
    if(K*dt<9. || K<=0 || K>n || (certificate && !tangent))return -1;
    Model m(tab,th,dt,n);
    std::vector<Young> ring(K);
    Envelope env;
    double W=1.,X=rest,dW=0.,Z=0.,tv=0.;
    for(int t=0;t<n;++t){
        double *a=trace+t*width;
        a[5]=W;a[6]=X;
        Cell old=m.step(X,input[t],dt);
        a[8]=old.prob;
        double f=W*old.prob,df=0.,ds=0.;
        double b=W-f,db=0.,mean=W*X;
        if(tangent){
            // Z is W*dX, so the merge tangent never divides by a small queue mass.
            double dy=push(m.pull(old,input[t],1.,0.),Z,W,di[t],dth);
            double dp=push(m.pull(old,input[t],0.,1.),Z,W,di[t],dth);
            df=dW*old.prob+dp;
            db=dW-df;
            ds=(1.-old.prob)*dy;
        }
        Young enter;
        double sum=0.,dsum=0.;
        for(int j=std::max(1,t-K+1);j<=t;++j){
            Young &y=ring[j%K];
            auto c=m.step(y.x,input[t],m.active[t-j]);
            mean+=y.w*y.x;
            double reset=y.w*c.prob;
            f+=reset;
            if(tangent){
                double dx=push(m.pull(c,input[t],1.,0.),y.dx,1.,di[t],dth);
                double dp=push(m.pull(c,input[t],0.,1.),y.dx,1.,di[t],dth);
                double split=y.dw*c.prob+y.w*dp;
                df+=split;
                y.dw-=split;
                y.dx=dx;
            }
            y.w-=reset;
            y.x=c.out;
            if(t-j+1==K)enter=y;
            else {sum+=y.w;dsum+=y.dw;}
        }
        if(certificate){
            env.step(m,input[t],di[t],dth,t>=K,enter.x,enter.dx,a);
            tv+=W*std::max(std::abs(a[9]-old.prob),std::abs(a[10]-old.prob));
            a[13]=std::min(1.,tv);
        }
        W=b+enter.w;
        if(!(W>0. && f>=0. && f<=1.))return -2;
        X=old.out+(enter.w/W)*(enter.x-old.out);
        if(tangent){
            dW=db+enter.dw;
            Z=ds+enter.w*enter.dx+db*(old.out-X)+enter.dw*(enter.x-X);
        }
        ring[(t+1)%K]=Young{rest,f,0.,df};
        a[0]=f;a[1]=df;a[2]=W+sum+f;a[3]=dW+dsum+df;a[4]=mean;a[7]=X;
    }
    return 0;
}

extern "C" int reduce_adjoint(const double *tab,const double *th,double dt,
    const double *input,int n,int K,const double *trace,const double *cost,
    double *dth,double *di){
    Model m(tab,th,dt,n);
    std::vector<double> val(n+1),U(n+1),D(n+1);
    std::vector<double> mass(K);
    std::vector<Cell> tape(K);
    std::fill(dth,dth+6,0.);
    std::fill(di,di+n,0.);
    auto local=[&](int t,const Cell &c,double w,double vx,double diff){
        auto g=m.pull(c,input[t],(1.-c.prob)*vx,diff);
        di[t]+=w*g.input;
        for(int j=0;j<6;j++)dth[j]+=w*g.param[j];
        return g.x;
    };
    for(int j=n-1;j>=0;--j){
        const double *a=trace+width*j;
        auto tail=m.step(a[6],input[j],dt);
        double v=U[j+1]+D[j+1]*(tail.out-a[7]);
        double diff=cost[j]+val[j+1]-v;
        D[j]=local(j,tail,a[5],D[j+1],diff);
        U[j]=v+tail.prob*diff;
        if(!j)break;
        int end=std::min(j+K,n);
        double x=rest,w=trace[width*(j-1)];
        for(int t=j;t<end;++t){
            auto &c=tape[t-j];
            c=m.step(x,input[t],m.active[t-j]);
            mass[t-j]=w;
            w-=w*c.prob;
            x=c.out;
        }
        // Terminal value of this young branch includes its contribution to the mean.
        v=U[end]+D[end]*(x-trace[width*(end-1)+7]);
        double vx=D[end];
        for(int t=end-1;t>=j;--t){
            const auto &c=tape[t-j];
            diff=cost[t]+val[t+1]-v;
            vx=local(t,c,mass[t-j],vx,diff);
            v+=c.prob*diff;
        }
        val[j]=v;
    }
    return 0;
}

extern "C" int enclose(const double *tab,const double *th,double dt,const double *input,
    int n,int K,const double *trace,const double *dth,const double *di,
    const double *cost,double *out){
    // Enclose expectations and directional derivatives for the *unmerged* model.
    Model m(tab,th,dt,n);
    std::vector<R> u(n+1),du(n+1),v(n+1),dv(n+1);
    std::vector<double> prob(K),dprob(K);
    for(int j=n-1;j>=0;--j){
        const double *a=trace+width*j;
        R p(a[9],a[10]),dp(a[11],a[12]);
        R fire=R(cost[j])+v[j+1];
        u[j]=mix(fire,u[j+1],p);
        du[j]=mix(dv[j+1],du[j+1],p)+dp*(fire-u[j+1]);
        if(!j)break;
        int end=std::min(j+K,n);
        double x=rest,dx=0.;
        for(int t=j;t<end;++t){
            auto c=m.step(x,input[t],m.active[t-j]);
            prob[t-j]=c.prob;
            dprob[t-j]=push(m.pull(c,input[t],0.,1.),dx,1.,di[t],dth);
            dx=push(m.pull(c,input[t],1.,0.),dx,1.,di[t],dth);
            x=c.out;
        }
        R r=u[end],dr=du[end];
        for(int t=end-1;t>=j;--t){
            R f=R(cost[t])+v[t+1];
            dr=mix(dv[t+1],dr,prob[t-j])+dprob[t-j]*(f-r);
            r=mix(f,r,prob[t-j]);
        }
        v[j]=r;dv[j]=dr;
    }
    out[0]=u[0].l;out[1]=u[0].h;out[2]=du[0].l;out[3]=du[0].h;
    return 0;
}
