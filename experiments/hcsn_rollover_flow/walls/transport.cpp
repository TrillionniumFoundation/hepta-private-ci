// Moving-interval population cell, including a full six-column forward JVP.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <vector>
using std::vector;
constexpr int M=6;
double table[4096][8];

template<int n>struct Jet{
    double v;
    std::array<double,n> d{};
    Jet(double val=0):v(val){}
    Jet operator+(const Jet& y)const{
        Jet z(v+y.v);
        for(int i=0;i<n;i++)z.d[i]=d[i]+y.d[i];
        return z;
    }
    Jet operator-(const Jet& y)const{
        Jet z(v-y.v);
        for(int i=0;i<n;i++)z.d[i]=d[i]-y.d[i];
        return z;
    }
    Jet operator*(const Jet& y)const{
        Jet z(v*y.v);
        for(int i=0;i<n;i++)z.d[i]=v*y.d[i]+d[i]*y.v;
        return z;
    }
    Jet operator/(const Jet& y)const{
        Jet z(v/y.v);
        for(int i=0;i<n;i++)z.d[i]=(d[i]-z.v*y.d[i])/y.v;
        return z;
    }
};
template<int n>Jet<n> xp(Jet<n> x){
    Jet<n> y(std::exp(x.v));
    for(int i=0;i<n;i++)y.d[i]=y.v*x.d[i];
    return y;
}
template<int n>Jet<n> field(Jet<n> x,int offset){
    auto z=(x+.05+8.)*256.;
    if(!(z.v>=0 && z.v<4096))throw std::domain_error("table");
    int j=int(z.v);
    auto r=z-double(j);
    const double* q=table[j]+offset;
    auto v=((r*q[3]+q[2])*r+q[1])*r+q[0];
    return offset ? v*1.5 : v*x;
}
struct Quality{
    double mass=0,derivative=0,moment=0,d_moment=0,minimum=1,rate=1.e15;
    template<int n>void check(Jet<n> residual,bool balance){
        if(!std::isfinite(residual.v))throw std::domain_error("nan");
        auto& a=balance?mass:moment;
        auto& b=balance?derivative:d_moment;
        a=std::max(a,std::abs(residual.v));
        for(auto x:residual.d){
            if(!std::isfinite(x))throw std::domain_error("derivative");
            b=std::max(b,std::abs(x));
        }
    }
    void print(){
        std::printf("%.17g %.17g %.17g %.17g %.17g %.17g\n",
                    mass,derivative,moment,d_moment,minimum,rate);
    }
};
template<int n>struct Cell{
    using J=Jet<n>;
    vector<J> p,age,reset,diag,sub,sup,inv,loss,speed;
    J hold,reborn,lower,upper,recovery,quote,mean,birth_age,signal;
    int m;
    Cell(int count):p(count),age(count),reset(count),diag(count),sub(count),
      sup(count),inv(count),loss(count),speed(count),m(count){}
    // One LU decomposition, reused for probability and the first age moment.
    void solve(vector<J>& b){
        for(int j=1;j<m;j++)b[j]=b[j]-sub[j]*b[j-1];
        b[m-1]=b[m-1]*inv[m-1];
        for(int j=m-2;j>=0;j--)b[j]=(b[j]-sup[j]*b[j+1])*inv[j];
    }
    void step(const std::array<J,M>& par,double t,double dt,int layer,int profile,
              bool reflect,J from,Quality& test,bool fixed_grid){
        const double h=1./m,phase=.45*layer;
        const J gain=par[4],sigma=par[5],r0=field(J(0),4);
        const auto L=[&](double s){return par[0]+par[2]*std::sin(1.3*s+phase);};
        const auto U=[&](double s){return par[1]+par[3]*std::cos(1.1*s+phase);};
        const J lo=L(t),width=U(t)-lo;
        if(!(width.v>.15))throw std::domain_error("interval");
        J dl=(lo-L(t-dt))/dt,dw=(width-(U(t-dt)-L(t-dt)))/dt;
        if(fixed_grid)dl=dw=0;
        const J diff=sigma*sigma/(width*width*2.);
        const J D=diff*(1./(h*h));
        double src=profile==0?.065*std::sin(t*.9)+.018*std::cos(t*2.1):
                    .062*std::cos(t*1.4)-.03*std::sin(t*2.7);
        if(t==dt)recovery=gain*r0;
        J norm=0;
        for(int j=0;j<m;j++){
            J s=lo+width*((j+.5)*h);
            J f=(s-(layer?.019:-.012))/.033;
            reset[j]=xp(f*f*(-.5));
            norm=norm+reset[j];
            loss[j]=reflect?field(s,4)*.15+.24:((j==0||j==m-1)?D*2.:J(0));
            if(profile==2 && reflect)loss[j]=0;
            diag[j]=loss[j]*dt+1.;
        }
        // The first p represents the normalized physical profile at t=0.
        if(t==dt){
            J w0=U(0)-L(0),total=0;
            for(int j=0;j<m;j++){
                J f=(L(0)+w0*((j+.5)*h)-(layer?.019:-.012))/.033;
                p[j]=xp(f*f*(-.5));
                if(profile==2)p[j]=reflect?1.:std::sin(std::acos(-1.)*(j+.5)*h);
                total=total+p[j];
            }
            for(auto& a:p)a=a/total;
        }
        for(int j=1;j<m;j++){
            const double y=j*h;
            J s=lo+width*y;
            J mu=recovery-field(s,0)-gain*field(s,4)+from*.55+src*(layer?.23:1.);
            if(profile==2)mu=0;
            J b=(mu-dl-dw*y)/width;
            speed[j]=b;
            J fw=D+b*(.5/h),bw=D-b*(.5/h);
            test.rate=std::min({test.rate,fw.v,bw.v});
            if(!(fw.v>0 && bw.v>0))throw std::domain_error("nonpositive rates");
            diag[j-1]=diag[j-1]+fw*dt;
            diag[j]=diag[j]+bw*dt;
            sub[j]=fw*(-dt);
            sup[j-1]=bw*(-dt);
        }
        inv[0]=J(1)/diag[0];
        for(int j=1;j<m;j++){
            sub[j]=sub[j]*inv[j-1];
            J pivot=diag[j]-sub[j]*sup[j-1];
            if(!(pivot.v>0))throw std::domain_error("pivot");
            inv[j]=J(1)/pivot;
        }
        J release=hold*(-std::expm1(-1.25*dt));
        if(profile==2)release=0;
        hold=hold-release;
        reborn=reborn+release;
        J old_moment=0,old_age=0;
        for(int j=0;j<m;j++){
            p[j]=p[j]+release*(reset[j]/norm);
            old_moment=old_moment+p[j]*((j+.5)*h);
            old_age=old_age+age[j];
        }
        solve(p);
        for(int j=0;j<m;j++)age[j]=age[j]+p[j]*dt;
        solve(age);
        J lost=0,risk=0,alive=0,age_loss=0,moment=0;
        J rhs=diff*(p[0]-p.back())/h;
        quote=mean=birth_age=0;
        for(int j=0;j<m;j++){
            double y=(j+.5)*h;
            J s=lo+width*y;
            lost=lost+p[j]*loss[j];
            alive=alive+p[j];
            risk=risk+p[j]*field(s,4);
            quote=quote+p[j]*(xp(s)-1.);
            mean=mean+p[j]*s;
            birth_age=birth_age+age[j];
            age_loss=age_loss+loss[j]*age[j];
            moment=moment+p[j]*y;
            if(j)rhs=rhs+speed[j]*(p[j-1]+p[j])*.5;
            rhs=rhs-p[j]*loss[j]*y;
            test.minimum=std::min({test.minimum,p[j].v,age[j].v});
        }
        hold=hold+lost*dt;
        J edge=reflect?width*diff/h:D*2.;
        lower=lower+edge*p.front()*dt;
        upper=upper+edge*p.back()*dt;
        test.check(hold+alive-1.,true);
        if(!reflect)test.check(hold+reborn-lower-upper,true);
        else if(profile!=2)test.check(lost-(risk*.15+alive*.24),true);
        test.check(moment-old_moment-rhs*dt,false);
        test.check(birth_age-old_age-(alive-age_loss)*dt,false);
        recovery=recovery+(gain*(risk+r0*hold)-recovery)*(-std::expm1(-.03*dt));
        signal=quote+(upper-lower)*(reflect?.4:.04)+birth_age*.005;
    }
    void emit(){
        for(J a:{quote,mean,hold,reborn,birth_age,lower,upper,recovery,signal}){
            std::printf("%.17g",a.v);
            for(double b:a.d)std::printf(" %.17g",b);
            std::puts("");
        }
    }
};

template<int n>void run(int m,int steps,int profile,bool reflect,bool fixed_grid){
    std::array<Jet<n>,M> params;
    for(int i=0;i<M;i++){
        if(std::scanf("%lf",&params[i].v)!=1)throw std::runtime_error("input");
        if(n>0)params[i].d[i]=1;
    }
    double dt=6./steps;
    Quality quality;
    Cell<n> first(m),second(m);
    for(int k=1;k<=steps;k++){
        first.step(params,k*dt,dt,0,profile,reflect,0.,quality,fixed_grid);
        second.step(params,k*dt,dt,1,profile,reflect,first.signal,quality,fixed_grid);
    }
    quality.print();
    first.emit();
    second.emit();
}

int main(){
    if(std::fread(table,sizeof(table),1,stdin)!=1)return 1;
    int n,t,f,r,k,b;
    while(std::scanf("%d%d%d%d%d%d",&n,&t,&f,&r,&k,&b)==6){
        if(n<2||n>4096||t<1||t>8192)return 2;
        if(b)run<6>(n,t,f,r,k);
        else run<0>(n,t,f,r,k);
    }
    return 0;
}
