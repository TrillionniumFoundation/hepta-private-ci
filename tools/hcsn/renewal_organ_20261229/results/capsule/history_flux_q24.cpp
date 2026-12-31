// Six signed Q24 outputs: three stationary channels and three derivatives.
#include "history_flux_q24.hpp"
#include <algorithm>
#include <array>
#include <iostream>
#include <cstdint>
namespace hcsn_flux96 {
using I=std::int64_t;
using L=__int128;
constexpr I B=1LL<<59;
constexpr I Q=1LL<<24;
struct Result{
    bool valid=false;
    std::array<I,6> values{};
};
static I decay(L d){
    if(d>=L(64)*Q*B)return 0;
    const I z=I(d/(64*Q));
    I d0=B,v=B;
    for(I i=1;i<=20;++i){
        d0=I((L(d0)*z/B)/i);
        if(i%2)v-=d0;
        else v+=d0;
    }
    for(int j=0;j<6;++j)v=I(L(v)*v/B);
    return v;
}
static I nearest(I x){
    I m=x>=0?x:-x;
    const I div=B/Q;
    I q=m/div,r=m%div;
    if(r>div/2 || (r==div/2 && (q&1)))++q;
    return x<0?-q:q;
}
Result evaluate(I u){
    if(u< -10000*Q||u>10000*Q)return {};
    L scores[96]{};
    for(int j=0;j<96;++j)scores[j]=L(atoms[j][0])*2048*Q-L(atoms[j][1])*u;
    const L top=*std::max_element(scores,scores+96);
    L sum=0,slope=0,moment[3]{},mixed[3]{};
    for(int j=0;j<96;++j){
        const auto& row=atoms[j];
        const I p=I(L(decay(top-scores[j]))*row[2]/B);
        sum+=p;
        slope+=L(p)*row[1];
        for(int k=0;k<3;++k){
            moment[k]+=L(p)*row[3+k];
            mixed[k]+=L(p)*(L(row[3+k])*row[1]/B);
        }
    }
    if(sum<=0)return {};
    Result out;
    out.valid=true;
    const I s=I(slope/sum);
    for(int k=0;k<3;++k){
        I v=I(moment[k]/sum);
        I g=I(L(v)*s/B)-I(mixed[k]/sum);
        out.values[k]=nearest(v);
        out.values[k+3]=nearest(g);
    }
    return out;
}
}
#ifndef HCSN_FLUX_NO_MAIN
int main(){
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::int64_t u;
    while(std::cin>>u){
        auto r=hcsn_flux96::evaluate(u);
        std::cout<<int(r.valid);
        for(auto k:r.values)std::cout<<' '<<k;
        std::cout<<'\n';
    }
    return std::cin.eof()?0:2;
}
#endif
