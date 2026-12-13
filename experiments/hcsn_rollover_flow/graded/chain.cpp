// A fixed-delay quotation relay. Only the read log quote reaches the next cell.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <stdexcept>
#include <utility>

using Real=long double;
constexpr int depth=1024;
constexpr Real A=.225L, B=.00675L, mu=A/(1+B), nu=2*B/(1+B);
static double table[4096*8];
struct Eval {Real c,r,dc,dr;};

Eval model(Real s){
    Real t=(s+.05L+8)*256;
    if(!(t>=0 && t<4096)) throw std::runtime_error("range");
    int i=int(t);
    Real x=t-i;
    const double *v=table+8*i;
    Real k=v[0]+x*(v[1]+x*(v[2]+x*v[3]));
    Real r=v[4]+x*(v[5]+x*(v[6]+x*v[7]));
    return {s*k,1.5L*r,k+s*256*(v[1]+x*(2*v[2]+3*x*v[3])),
            384*(v[5]+x*(2*v[6]+3*x*v[7]))};
}

std::pair<Real,Real> late(Real u) {
    Real s=0,h=model(0).r,ds=0,dh=0;
    for(int i=0;i<120;i++) {
        Real mid=s;
        for(int it=0;;it++) {
            if(it>=24)throw std::runtime_error("Newton");
            auto f=model(mid);
            Real d=1+A*f.dc+mu*f.dr;
            Real res=mid-s+A*(f.c-(i==0?u:0))+mu*(f.r-h);
            if(std::abs(res)>2.e-18L){mid-=res/d;continue;}
            Real j=(ds+mu*dh+(i==0?A:0))/d;
            ds=2*j-ds;
            dh=(1-nu)*dh+nu*f.dr*j;
            s=2*mid-s;
            h=(1-nu)*h+nu*f.r;
            break;
        }
    }
    return {std::log1p(std::expm1(s)),ds};
}

// Rational interpolation of two local affine inverses. No class input.
std::pair<Real,Real> receive(Real x,Real gain){
    constexpr Real a=.04235048770716011L;
    Real l=gain/(-.362498667478041L), h=gain/.001970726794512018L;
    Real low=l*x,high=-.5L+h*(x-a);
    Real y=x-a,u=x*x*x*x,v=y*y*y*y,w=u+v;
    Real dw=4*(x*x*x*v-y*y*y*u)/(w*w);
    return {(v*low+u*high)/w,(v*l+u*h)/w+(high-low)*dw};
}

struct Trial {
    Real answer,grad,min_suffix,max_suffix,largest_dist;
    int failed;
};

Trial run(uint64_t seed,Real delta,Real read_noise,Real gain){
    auto bit=[&](){
        seed=seed*6364136223846793005ULL+1442695040888963407ULL;
        return int(seed>>63);
    };
    int label=bit();
    Real u=-.5L*label+delta,grad[depth],largest=0;
    for(int i=0;i<depth;i++){
        auto [s,ds]=late(u);
        auto [f,df]=receive(s+(2*bit()-1)*read_noise,gain);
        int b=bit();
        u=(1-2*b)*f-.5L*b+(2*bit()-1)*4e-11L;
        grad[i]=(1-2*b)*df*ds;
        label^=b;
        largest=std::max(largest,std::abs(u+.5L*label));
        if(largest>4e-7L)return {u,0,0,0,largest,i+1};
    }
    Real g=1,lo=1,hi=1;
    for(int i=depth-1;i>=0;i--){
        g*=grad[i];
        lo=std::min(lo,std::abs(g));hi=std::max(hi,std::abs(g));
    }
    return {u,g,lo,hi,largest,0};
}

int main(){
    if(std::numeric_limits<Real>::digits<64 || fread(table,8,4096*8,stdin)!=4096*8)return 2;
    for(int n=1;n<=16;n++){
        uint64_t key=814*uint64_t(n)+71291;
        Real delta=n%2?1.8e-7L:-1.8e-7L;
        for(Real gain: {1.L,.9996L}){
            Real eps=1.e-8L;
            auto a=run(key,delta,1e-13L,gain);
            auto b=run(key,delta+eps,1e-13L,gain);
            auto c=run(key,delta-eps,1e-13L,gain);
            if(a.failed||b.failed||c.failed)return 3;
            Real fd=(b.answer-c.answer)/(2*eps);
            printf("%d,%.4Lf,%.12Lf,%.12Lf,%.12Lf,%.12Le,%.12Le\n",
                n,gain,a.grad,a.min_suffix,a.max_suffix,a.largest_dist,std::abs(fd-a.grad));
        }
        for(Real e:{1e-11L,1e-10L,1e-9L,1e-8L,1e-7L,.007L}){
            auto r=run(key,delta,e,1.L);
            fprintf(stderr,"%d,%.0Le,%d,%.9Le\n",n,e,r.failed,r.largest_dist);
        }
    }
    return 0;
}
