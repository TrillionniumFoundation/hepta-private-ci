// Controlled operation of ONE implicit cell per class and sequence.
// Only adjacent fast readings and the previous command are visible to the controller.
#include <array>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
using Input=std::array<double,1024>;
double table[4096*8],rest;
constexpr double delta=.45,slow=1./1.00675;

namespace charge {
constexpr double k=.01,eps=.0135,B=eps/2,A=delta/2;
struct F { double cost,risk,dc,dr; };
struct State { double s,h; };
F field(double m){
    double t=(m+.05+8)*256;
    if(!(t>=0 && t<4096))throw std::runtime_error("table domain");
    int i=int(t);
    double x=t-i;
    const double* a=table+8*i;
    double K=a[0]+x*(a[1]+x*(a[2]+x*a[3]));
    double r=1.5*(a[4]+x*(a[5]+x*(a[6]+x*a[7])));
    return {m*K,r,K+m*256*(a[1]+x*(2*a[2]+3*x*a[3])),
            384*(a[5]+x*(2*a[6]+3*x*a[7]))};
}
inline double ell(F f,double h){return (f.risk-h)/(1+B);}
double steer(State obs,double add) {
    double x=obs.s;
    for(int it=0;it<16;++it) {
        F f=field(x);
        double l=ell(f,obs.h);
        double r=x-obs.s-A*(add+k*l);
        if(std::abs(r)<2.e-15)return add+f.cost+(1.+k)*l;
        x-=r/(1.-A*k*slow*f.dr);
    }
    throw std::runtime_error("control residual");
}
State step(State z,double command) {
    if(!(std::abs(command)<=1.1))throw std::runtime_error("drive");
    double x=z.s;
    for(int it=0;it<16;++it) {
        F f=field(x);
        double l=ell(f,z.h);
        double r=x-z.s+A*(f.cost+l-command);
        if(std::abs(r)<2.e-15)return {2*x-z.s,z.h+eps*l};
        x-=r/(1.+A*(f.dc+slow*f.dr));
    }
    throw std::runtime_error("plant residual");
}
inline double charge_of(State z){return z.s/delta-k*(z.h-rest)/eps;}
inline double observe(double s,double y,double u) {
    F f=field(.5*(s+y));
    return f.risk+(1.-B)*((y-s)/delta+f.cost-u);
}
inline double read(double s){return std::log1p(std::expm1(s));}
double terminal(State z,double goal){
    F f=field(.5*(z.s+goal));
    return (goal-z.s)/delta+f.cost+ell(f,z.h);
}
std::uint32_t code(double z,double span,int bits){
    if(!(std::abs(z)<=span))throw std::runtime_error("quantizer");
    return std::uint32_t(std::round(.5*(1.+z/span)*((1u<<bits)-1)));
}
double decode(std::uint32_t n,double span,int bits){
    return span*(2.*double(n)/((1u<<bits)-1)-1.);
}
double pair(double a,double b) {
    F f=field((a+b)*.5);
    double h=f.risk+(1.+B)*((b-a)/delta+f.cost);
    return charge_of({a,h});
}
using Record=std::array<double,22>;
Record sequence(const Input& row,double alpha,double bias) {
    State z{0.,rest},obs=z,free=z;
    double peak=0,observer=0,prefix=0,control=0,motion=0,radius=0,slow_peak=0;
    for(double v:row) {
        double add=alpha*v;
        double u=steer(obs,add);
        State next=step(z,u+bias);
        free=step(free,add);
        double x=read(next.s);
        obs={x,observe(obs.s,x,u)};
        peak=std::max(peak,std::abs(charge_of(next)-charge_of(z)-add));
        z=next;
        prefix+=add;
        motion=std::max(motion,std::abs(prefix-charge_of(z)));
        observer=std::max(observer,std::abs(obs.h-z.h));
        control=std::max(control,std::abs(u));
        radius=std::max(radius,std::abs(z.s));
        slow_peak=std::max(slow_peak,std::abs(z.h-rest));
    }
    // Two alternate terminal reads branch from the identical state.
    State tail=step(z,0.);
    double a=read(z.s),b=read(tail.s);
    const int bits=23;
    double qa=decode(code(a,.125,bits),.125,bits);
    double qb=decode(code(b,.125,bits),.125,bits);
    double u=terminal(obs,delta*charge_of(obs));
    State project=step(z,u);
    double y=read(project.s);
    double codes[4];
    for(int i=0;i<4;i++)codes[i]=double(code(y,.025,16+i));
    double raw_command=terminal(free,delta*charge_of(free));
    double baseline=std::abs(raw_command)<=1.1?step(free,raw_command).s/delta:charge_of(free);
    return {pair(a,b)/alpha,pair(qa,qb)/alpha,y/(delta*alpha),codes[0],codes[1],
            codes[2],codes[3],peak,observer,motion,control,radius,slow_peak,
            std::abs(u),baseline/alpha,double(std::abs(raw_command)>1.1),
            std::abs(y/delta-charge_of(z)),std::max(std::abs(a),std::abs(b)),
            project.s,project.h,y,observe(obs.s,y,u)};
}
}
#ifndef CHARGE_LIBRARY
int main() {
    if(fread(table,8,4096*8,stdin)!=4096*8)return 1;
    rest=charge::field(0.).risk;
    double scale,bias;
    if(fread(&scale,8,1,stdin)!=1 || !(scale>0))return 2;
    if(fread(&bias,8,1,stdin)!=1 || !(std::abs(bias)<=1.e-11))return 2;
    Input row;
    std::vector<Input> rows;
    while(fread(row.data(),8,row.size(),stdin)==row.size())rows.push_back(row);
    if(rows.empty() || rows.size()>4096)return 3;
    std::vector<charge::Record> out(rows.size());
    #pragma omp parallel for schedule(dynamic,8)
    for(int n=0;n<int(rows.size());++n)out[n]=charge::sequence(rows[n],scale,bias);
    if(fwrite(out.data(),sizeof(out[0]),out.size(),stdout)!=out.size())return 4;
    return 0;
}
#endif
