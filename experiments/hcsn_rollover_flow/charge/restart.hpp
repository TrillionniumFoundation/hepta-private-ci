#pragma once
// Include after slot.cpp. Only the plant step sees the true slow coordinate.
#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>

namespace charge {
namespace restart_detail {
constexpr double rho=(1.-B)/(1.+B);
constexpr double nu=1.-rho;

// The controller remembers the issued command. The plant sees a biased drive.
inline State advance(State &z,double prior,double command,double &peak) {
    const double applied=command+8.e-13;
    if(!(std::abs(command)<=.53 && std::abs(applied)<=.53))
        throw std::runtime_error("restart drive outside .53");
    z=step(z,applied);
    peak=std::max(peak,std::abs(applied));
    const double fast=read(z.s);
    return {fast,observe(prior,fast,command)};
}

template<typename Residual>
inline double solve(double lo,double hi,int rounds,const Residual &f) {
    if(!(f(lo)>0. && f(hi)<0.))throw std::runtime_error("restart bracket");
    for(int j=0;j<rounds;++j) {
        const double mid=.5*(lo+hi);
        const double r=f(mid);
        if(!std::isfinite(r))throw std::runtime_error("restart residual");
        if(r==0.)return mid;
        if(r>0.)lo=mid;
        else hi=mid;
    }
    const double x=.5*(lo+hi);
    if(!(std::abs(f(x))<1.e-10))throw std::runtime_error("restart tolerance");
    return x;
}

using Prefix=std::array<double,10>;
inline Prefix approach(State estimate,double target) {
    Prefix path;
    for(double &value:path) {
        const double u=std::clamp(terminal(estimate,target),-.528,.528);
        estimate=step(estimate,u);
        value=estimate.s;
    }
    if(!(std::abs(path.back()-target)<1.e-11))
        throw std::runtime_error("restart target not reached");
    path.back()=target;
    return path;
}
} // namespace restart_detail

// One physical pre-read, then 67 tracking controls. Prefix simulation and
// scalar root finding act on the estimate only, leaving the plant untouched.
inline void erase67(State &z,double &peak) {
    using namespace restart_detail;
    State obs=advance(z,read(z.s),0.,peak);
    constexpr double lo=-.04,hi=.50;
    const Prefix low=approach(obs,lo),high=approach(obs,hi);
    for(std::size_t i=0;i<low.size();++i)
        if(!(low[i]<=high[i]))throw std::runtime_error("restart prefix order");

    const double hold=std::pow(rho,55);
    auto residual=[&](double x) {
        double s=obs.s,h=obs.h;
        for(std::size_t i=0;i<low.size();++i) {
            const double next=std::clamp(x,low[i],high[i]);
            h=rho*h+nu*field(.5*(s+next)).risk;
            s=next;
        }
        // 55 holds at x, then the midpoints .7*x and .2*x.
        const double h65=hold*h+(1.-hold)*field(x).risk;
        const double h66=rho*h65+nu*field(.7*x).risk;
        return rho*h66+nu*field(.2*x).risk-rest;
    };
    const double x=solve(lo,hi,34,residual);
    for(std::size_t i=0;i<67;++i) {
        double target=x;
        if(i<low.size())target=std::clamp(x,low[i],high[i]);
        if(i==65)target=.4*x;
        if(i==66)target=0.;
        obs=advance(z,obs.s,terminal(obs,target),peak);
    }
}

// The caller supplies the adjacent-reading estimate from the terminal read.
// The pulse.py two-step law assumes |s|<=.003 and |h-rest|<=.002 on entry.
inline void reset2(State &z,State obs,double &peak) {
    using namespace restart_detail;
    auto residual=[&](double x) {
        return rho*rho*(obs.h-rest)+nu*rho*(field(.5*(obs.s+x)).risk-rest)
               +nu*(field(.5*x).risk-rest);
    };
    const double x=solve(-.21,.21,38,residual);
    obs=advance(z,obs.s,terminal(obs,x),peak);
    advance(z,obs.s,terminal(obs,0.),peak);
}

// RETURN.md large-box law for |s|<=.023, |h-rest|<=.021. The first
// observation is reused for planning and the first physical command.
inline void reset13(State &z,State obs,double &peak) {
    using namespace restart_detail;
    const double hold=std::pow(rho,9);
    auto residual=[&](double x) {
        // The transitions to and from 1.5*x have the same midpoint.
        // Ten successive targets at 1.5*x give nine stationary midpoints.
        const double shoulder=nu*(field(1.25*x).risk-rest);
        const double g1=rho*(obs.h-rest)+nu*(field(.5*(obs.s+x)).risk-rest);
        const double g2=rho*g1+shoulder;
        const double g11=hold*g2+(1.-hold)*(field(1.5*x).risk-rest);
        const double g12=rho*g11+shoulder;
        return rho*g12+nu*(field(.5*x).risk-rest);
    };
    const double x=solve(-.10,.21,38,residual);
    obs=advance(z,obs.s,terminal(obs,x),peak);
    for(int i=0;i<10;++i)
        obs=advance(z,obs.s,terminal(obs,1.5*x),peak);
    obs=advance(z,obs.s,terminal(obs,x),peak);
    advance(z,obs.s,terminal(obs,0.),peak);
}
} // namespace charge
