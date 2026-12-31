// Four base-2^32 limbs, checked against the Q24 reference. No wide integer extension.
#include "history_flux_q24.hpp"
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
namespace hcsn_flux96_portable {
using U=std::uint64_t;
using I=std::int64_t;
using hcsn_flux96::atoms;
constexpr U T=U(1)<<32;
constexpr U B=U(1)<<59;
constexpr U Q=U(1)<<24;
struct Wide{
    U d[4]{};
    bool lt(const Wide& b)const{
        for(int j=3;j>=0;--j)if(d[j]!=b.d[j])return d[j]<b.d[j];
        return false;
    }
    void add(const Wide& b){
        U c=0;
        for(int i=0;i<4;++i){
            U v=d[i]+b.d[i]+c;
            d[i]=v%T;c=v/T;
        }
        if(c)std::abort();
    }
    void subtract(const Wide& b){
        U c=0;
        for(int i=0;i<4;++i){
            U v=d[i]+T-b.d[i]-c;
            d[i]=v%T;c=1-v/T;
        }
        if(c)std::abort();
    }
    void half(){
        U carry=0;
        for(int i=3;i>=0;--i){
            U v=carry*T+d[i];
            carry=v%2;d[i]=v/2;
        }
    }
};
static Wide times(U a,U b){
    Wide out;
    const U v[2]={a%T,a/T},w[2]={b%T,b/T};
    for(int i=0;i<2;++i){
        U carry=0;
        for(int j=0;j<2;++j){
            U p=v[i]*w[j]+out.d[i+j]+carry;
            out.d[i+j]=p%T;carry=p/T;
        }
        out.d[i+2]=carry;
    }
    return out;
}
static U scale(U a,U b){
    const U al=a%T,ah=a/T,bl=b%T,bh=b/T;
    const U s1=al*bh+(al*bl)/T;
    const U s2=ah*bl+s1%T;
    const U hi=ah*bh+s1/T+s2/T;
    if(hi>=B)std::abort();
    return hi*32+(s2%T)/(U(1)<<27);
}
static U divide(Wide num,Wide den){
    for(int k=0;k<59;++k)den.add(den);
    U q=0;
    for(U bit=B;bit;bit/=2){
        if(!num.lt(den)){num.subtract(den);q+=bit;}
        den.half();
    }
    if(q>B)std::abort();
    return q;
}
static U decay(Wide d){
    const Wide threshold=times(64*Q,B);
    if(!d.lt(threshold))return 0;
    // d < 2^89, so d[3] = 0 and the quotient below fits in 59 bits.
    const U z=(d.d[2]*(U(1)<<34))+d.d[1]*4+d.d[0]/(U(1)<<30);
    U p=B,v=B;
    for(U i=1;i<=20;i++){
        p=scale(p,z)/i;
        if(i%2)v-=p;else v+=p;
    }
    for(int i=0;i<6;i++)v=scale(v,v);
    return v;
}
static I nearest(I a){
    U n=U(a>=0?a:-a),div=B/Q;
    U q=n/div,r=n%div;
    if(2*r>div||(2*r==div&&q%2))++q;
    return a<0?-I(q):I(q);
}
struct Result{bool valid=false;std::array<I,6> values{};};
Result evaluate(I u){
    if(u< -10000*I(Q)||u>10000*I(Q))return {};
    Wide score[96]{},best;
    for(int i=0;i<96;i++){
        U t=u<0?B-U(atoms[i][1]):U(atoms[i][1]);
        Wide v=times(U(-atoms[i][0]),2048*Q);
        v.add(times(U(u<0?-u:u),t));
        if(i==0||v.lt(best))best=v;
        score[i]=v;
    }
    Wide sum,slope,m[3]{},p[3]{};
    for(int i=0;i<96;i++){
        score[i].subtract(best);
        U w=scale(decay(score[i]),U(atoms[i][2]));
        sum.add(times(w,1));slope.add(times(w,U(atoms[i][1])));
        for(int k=0;k<3;k++){
            U f=U(atoms[i][k+3]),t=U(atoms[i][1]);
            m[k].add(times(w,f));
            p[k].add(times(w,scale(f,t)));
        }
    }
    Result r;
    U s=divide(slope,sum);
    for(int k=0;k<3;k++){
        U v=divide(m[k],sum);
        r.values[k]=nearest(I(v));
        r.values[k+3]=nearest(I(scale(v,s))-I(divide(p[k],sum)));
    }
    r.valid=true;
    return r;
}
}
#ifndef HCSN_FLUX_NO_MAIN
int main(){
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::int64_t u;
    while(std::cin>>u){
        auto r=hcsn_flux96_portable::evaluate(u);
        std::cout<<int(r.valid);
        for(auto k:r.values)std::cout<<' '<<k;
        std::cout<<'\n';
    }
    return std::cin.eof()?0:2;
}
#endif
