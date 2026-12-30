// Age-cohort renewal queue. One aggregate reset atom per integration step.
// The integral of the release gate is exact; the active dynamics use midpoint.
#include <algorithm>
#include <cmath>
#include <vector>
namespace {
constexpr double rest=.32, pi=3.14159265358979323846, hold=8.;
struct State{ double c,p,dc,dp; };
struct Cell{
    State start,mid;
    double step,force0,force1,out,hazard,prob,dpy,rate_threshold,active;
};
struct Direction { double x, input, param[6]; };

double gate_primitive(double t){
    if(t<=hold)return 0.;
    if(t>=hold+1.)return t-hold-.5;
    double z=t-hold;
    return .5*(z-std::sin(pi*z)/pi);
}
struct Model{
    const double *table,*theta;
    double dt;
    std::vector<double> active;
    State ref;
    Model(const double *tab,const double *cfg,double delta,int n)
        :table(tab),theta(cfg),dt(delta),active(n),ref(get(rest)) {
        for(int i=0;i<n;++i)
            active[i]=i*dt>=hold+1 ? dt :
                gate_primitive((i+1)*dt)-gate_primitive(i*dt);
    }
    State get(double x)const{
        if(x<=0.)return {0.,1.,0.,0.};
        // Python verifies an invariant interval and C++ checks both stage inputs.
        if(!(x<4.))return {NAN,NAN,NAN,NAN};
        int i=int(1024*x);
        const double *a=table+8*i;
        double z=x-i/1024.;
        return {((a[0]*z+a[2])*z+a[4])*z+a[6],
                ((a[1]*z+a[3])*z+a[5])*z+a[7],
                (3*a[0]*z+2*a[2])*z+a[4],
                (3*a[1]*z+2*a[3])*z+a[5]};
    }
    double force(double x,State s,double u)const{
        return rest-x-rest*theta[1]*u-theta[2]*(s.c-ref.c)-theta[3]*(s.p-ref.p);
    }
    Cell step(double x,double u,double duration)const{
        Cell a;
        a.active=duration;
        a.step=duration/theta[0];
        a.start=get(x);
        a.force0=force(x,a.start,u);
        double y=x+.5*a.step*a.force0;
        a.mid=get(y);
        a.force1=force(y,a.mid,u);
        a.out=x+a.step*a.force1;
        double r=a.mid.p,dr=a.mid.dp;
        for(int i=0;i<7;++i){dr*=2*r;r*=r;} // true debt Put to the 128th power
        a.rate_threshold=r;
        a.hazard=duration*(theta[4]*r+theta[5]);
        a.prob=-std::expm1(-a.hazard);
        a.dpy=(1.-a.prob)*duration*theta[4]*dr;
        return a;
    }
    // Local reverse-mode rule, shared by the derivative and adjoint passes.
    Direction pull(const Cell &a,double u,double dx,double dp)const{
        Direction z{};
        double d1=a.step*dx;
        double dy=dp*a.dpy-d1*(1.+theta[2]*a.mid.dc+theta[3]*a.mid.dp);
        double d0=.5*a.step*dy;
        z.x=dx+dy-d0*(1.+theta[2]*a.start.dc+theta[3]*a.start.dp);
        z.input=-rest*theta[1]*(d0+d1);
        z.param[0]=-(a.force1*dx+.5*a.force0*dy)*a.step/theta[0];
        z.param[1]=-rest*u*(d0+d1);
        z.param[2]=-d0*(a.start.c-ref.c)-d1*(a.mid.c-ref.c);
        z.param[3]=-d0*(a.start.p-ref.p)-d1*(a.mid.p-ref.p);
        z.param[4]=dp*(1.-a.prob)*a.active*a.rate_threshold;
        z.param[5]=dp*(1.-a.prob)*a.active;
        return z;
    }
};
}
extern "C" int advance(const double *table,const double *theta,double dt,
        const double *input,int n,const double *dtheta,const double *dinput,
        int tangent,double *out){
    Model m(table,theta,dt,n);
    std::vector<double> x(n+1,rest),w(n+1),dx(n+1),dw(n+1),m1(n+1),m2(n+1);
    w[0]=1.;
    for(int t=0;t<n;++t){
        double first=0.,second=0.,e1=0.,e2=0.;
        double fire=0.,dfire=0.,ux=0.,mass=0.,dmass=0.,tv=0.,peak=0.,small=1.,ca=0.,pu=0.;
        for(int j=0;j<=t;++j){
            if(w[j]==0. && dw[j]==0.)continue;
            const double h=(j==0)?dt:m.active[t-j];
            auto a=m.step(x[j],input[t],h);
            if(!(a.prob>=0. && a.prob<=1.) || !(a.out>=-4. && a.out<4.))return -1;
            double p=w[j]*a.prob;
            first+=a.prob*(m1[j]+w[j]);
            second+=a.prob*(m2[j]+2*m1[j]+w[j]);
            m1[j]*=1-a.prob;
            m2[j]*=1-a.prob;
            e1+=m1[j];
            e2+=m2[j];
            fire+=p;
            ux+=w[j]*x[j];
            ca+=w[j]*a.start.c;
            pu+=w[j]*a.start.p;
            if(tangent){
                auto push=[&](const Direction &b){
                    double y=b.x*dx[j]+b.input*dinput[t];
                    for(int k=0;k<6;++k)y+=b.param[k]*dtheta[k];
                    return y;
                };
                double dnew=push(m.pull(a,input[t],1.,0.));
                double dp=push(m.pull(a,input[t],0.,1.));
                double split=dw[j]*a.prob+w[j]*dp;
                dfire+=split;
                dw[j]-=split;
                dx[j]=dnew;
                peak=std::max(peak,std::abs(dnew));
                tv+=std::abs(dw[j]);
                dmass+=dw[j];
            }
            x[j]=a.out;
            w[j]-=p;
            small=std::min(small,w[j]);
            mass+=w[j];
        }
        w[t+1]=fire;
        dw[t+1]=dfire;
        m1[t+1]=first;m2[t+1]=second;
        double *a=out+13*t;
        a[0]=fire;a[1]=dfire;a[2]=mass+fire;a[3]=dmass+dfire;a[4]=ux;
        a[5]=.5*(tv+std::abs(dfire));a[6]=peak;a[7]=std::min(small,fire);
        a[8]=ca;a[9]=pu;a[10]=x[0];a[11]=e1+first;a[12]=e2+second-a[11]*a[11];
    }
    return 0;
}
extern "C" int adjoint(const double *table,const double *theta,double dt,
        const double *input,int n,const double *spike,const double *cost,
        double *dtheta,double *dinput){
    Model m(table,theta,dt,n);
    std::vector<double> value(n+1),mass(n);
    std::vector<Cell> tape(n);
    std::fill(dtheta,dtheta+6,0.);
    std::fill(dinput,dinput+n,0.);
    for(int j=n-1;j>=0;--j){
        // Replay just this branch, using its exact injection mass from the forward pass.
        double w=j==0?1.:spike[j-1],x=rest;
        if(w==0.)continue;
        for(int t=j;t<n;++t){
            const double h=(j==0)?dt:m.active[t-j];
            Cell a=m.step(x,input[t],h);
            tape[t]=a;
            mass[t]=w;
            x=a.out;
            w-=w*a.prob;
        }
        double v=0.,vx=0.;
        for(int t=n-1;t>=j;--t){
            const auto &a=tape[t];
            double delta=cost[t]+value[t+1]-v;
            auto grad=m.pull(a,input[t],(1.-a.prob)*vx,delta);
            for(int k=0;k<6;++k)dtheta[k]+=mass[t]*grad.param[k];
            dinput[t]+=mass[t]*grad.input;
            vx=grad.x;
            v+=a.prob*delta;
        }
        value[j]=v;
    }
    return 0;
}
