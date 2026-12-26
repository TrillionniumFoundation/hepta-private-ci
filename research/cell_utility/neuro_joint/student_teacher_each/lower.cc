// Lower rounded Bellman recursion, one or two periods at a time.
// Every mass vector has denominator 2^46. The affine mixture is rounded once.
#include <algorithm>
#include <cstdint>
#include <vector>

namespace {
using U=std::uint64_t;
using V=__uint128_t;
constexpr int F=46;
constexpr U scale=U(1)<<F;
struct Problem {
    int w,k,margin;
    const std::int32_t* shifts;
    const U* weights;
    bool valid(){
        if(!shifts || !weights || w<3 || w>100000 || k<1 || k>72) return false;
        V mass[12]{};
        margin=0;
        for(int i=0;i<k;i++){
            if(shifts[i]<=-w || shifts[i]>=w) return false;
            margin=std::max(margin,std::max(shifts[i],-shifts[i]));
            for(int j=0;j<12;j++) mass[j]+=weights[12*i+j];
        }
        for(auto x:mass) if(x>scale) return false;
        return true;
    }
    // alpha and beta branches have the same affine weights at the interior boundary.
    // 100 * scale^2 < 2^99 even before the final division.
    void reduce(const U* old,U* next,int rate,int side)const{
        std::vector<U> src(w+2*margin,0);
        std::copy(old,old+w,src.begin()+margin);
        std::fill(src.begin()+margin+w,src.end(),old[w-1]);
        for(int x=0;x<w;x++){
            V z[12]{};
            for(int i=0;i<k;i++){
                const U a=src[x+margin+shifts[i]];
                const U* v=weights+12*i;
                for(int j=0;j<12;j++) z[j]+=V(a)*v[j];
            }
            V no=*std::max_element(z,z+8);
            V yes=*std::max_element(z+8,z+12);
            V m=no*(100-rate)+yes*rate;
            if(side) m=std::max(m,100*(side==75?no:yes));
            next[x]=U(m>>F)/100;
        }
    }
};
}

extern "C" int advance(int side,int w,int k,const std::int32_t* shifts,const U* weights,U* state,
                         int first,int second){
    Problem p{w,k,0,shifts,weights};
    if(!state || (side!=75 && side!=95) || !p.valid() || state[w-1]>scale ||
       !std::is_sorted(state,state+w)) return 0;
    if(!first && !second){
        p.reduce(state,state,side,side);
        return 1;
    }
    if(first<0 || first>100 || second<0 || second>100 || first+second!=2*side) return 0;
    // The two rates are committed before the two steps. Per-label support may adapt.
    std::vector<U> a(w),b(w),c(w);
    p.reduce(state,a.data(),second,0);
    p.reduce(a.data(),b.data(),first,0);
    p.reduce(state,a.data(),first,0);
    p.reduce(a.data(),c.data(),second,0);
    for(int i=0;i<w;i++) state[i]=std::max(b[i],c[i]);
    return 1;
}
