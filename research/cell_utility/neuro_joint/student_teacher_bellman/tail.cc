// Truncated Bellman envelope over 8 non-event and 4 event laws.
// All coefficients and state entries have denominator 2^42.
#include <cstdint>
#include <vector>
#include <algorithm>

namespace {
using u64=std::uint64_t;
using wide=__uint128_t;
constexpr int BITS=42;
constexpr u64 ONE=u64(1)<<BITS;

template<int SHARE>
int advance(int width,int terms,const std::int32_t* shift,const u64* weights,u64* state){
    int edge=0;
    for(int i=0;i<terms;i++){
        if(shift[i]<=-width || shift[i]>=width) return 0;
        edge=std::max(edge,std::max(shift[i],-shift[i]));
    }
    for(int j=0;j<12;j++){
        wide total=0;
        for(int i=0;i<terms;i++) total+=weights[12*i+j];
        if(total>ONE) return 0;
    }
    if(state[width-1]>ONE || !std::is_sorted(state,state+width)) return 0;
    std::vector<u64> prev(width+2*edge);
    std::copy(state,state+width,prev.begin()+edge);
    std::fill(prev.begin()+edge+width,prev.end(),state[width-1]);
    for(int x=0;x<width;x++){
        wide mass[12]={};
        for(int i=0;i<terms;i++){
            const u64 factor=prev[x+edge+shift[i]];
            const u64* values=weights+12*i;
            for(int j=0;j<12;j++) mass[j]+=wide(factor)*values[j];
        }
        const wide no=*std::max_element(mass,mass+8), yes=*std::max_element(mass+8,mass+12);
        // Largest intermediate is 20 * 2^84. Only one downward rounding per update.
        if constexpr(SHARE==75)
            state[x]=u64(std::max(4*no,no+3*yes)>>(BITS+2));
        else
            state[x]=u64(std::max(20*yes,no+19*yes)>>BITS)/20;
    }
    return 1;
}
}

extern "C" int bellman(int share,int width,int terms,const std::int32_t* shifts,
                        const std::uint64_t* weights,std::uint64_t* state){
    if(!shifts || !weights || !state || width<3 || width>1000000 || terms<1 || terms>64) return 0;
    if(share==75) return advance<75>(width,terms,shifts,weights,state);
    if(share==95) return advance<95>(width,terms,shifts,weights,state);
    return 0;
}
