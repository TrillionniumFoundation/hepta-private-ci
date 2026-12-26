// Independent upper recursion. Traverse one entire source law at a time, in
// ascending score order. Ceiling masses and the final affine reduction.
#include <algorithm>
#include <vector>
#include <cstdint>

namespace {
using U=std::uint64_t;
using T=__uint128_t;
constexpr U P=U(1)<<49;
}

extern "C" int increase(int side,int length,const std::int32_t* move,const U* values,U* curve,U left){
    if(!move || !values || !curve || (side!=75 && side!=95) ||
       length<721 || length>100000 || !left || curve[0]<left ||
       curve[length-1]>P || !std::is_sorted(curve,curve+length)) return 0;
    for(int i=0;i<72;i++) if(move[i]<-720 || move[i]>720) return 0;
    std::vector<U> prev(length+1440,P);
    std::fill_n(prev.begin(),720,left);
    std::copy(curve,curve+length,prev.begin()+720);
    std::vector<T> a(length),b(length),t(length);
    for(int j=0;j<12;j++){
        T mass=0;
        std::fill(t.begin(),t.end(),0);
        for(int i=0;i<72;i++){
            U w=values[j*72+i];
            mass+=w;
            if(mass>P+72) return 0;
            if(!w) continue;
            const U* points=prev.data()+720+move[i];
            for(int v=0;v<length;v++) t[v]+=T(w)*points[v];
        }
        if(mass<P) return 0;
        auto& best=j<4 ? b:a;
        for(int v=0;v<length;v++) best[v]=std::max(best[v],t[v]);
    }
    for(int v=0;v<length;v++){
        const T mix=(100-side)*a[v]+side*b[v];
        const T other=100*(side==75 ? a[v]:b[v]);
        const T den=100*P;
        curve[v]=std::min(P,U((std::max(mix,other)+den-1)/den));
    }
    return 1;
}
