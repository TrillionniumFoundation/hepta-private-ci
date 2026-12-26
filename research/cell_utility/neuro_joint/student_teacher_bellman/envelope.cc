// Two conditional groups, 8 and 4 laws. Outward rounding is selected once per update.
#include <algorithm>
#include <cstdint>
#include <vector>

namespace {
using u64=std::uint64_t;
using large=__uint128_t;
constexpr int NBIT=42;
constexpr u64 UNIT=u64(1)<<NBIT;
}

extern "C" int envelope(int up,int width,int count,const std::int32_t* moves,
                         const u64* laws,const u64* state,u64* values){
    if((up!=0 && up!=1) || !state || !values || !moves || !laws || width<3 ||
       width>1000000 || count<1 || count>64) return 0;
    int margin=0;
    for(int i=0;i<count;i++){
        if(moves[i]<=-width || moves[i]>=width) return 0;
        margin=std::max(margin,std::max(moves[i],-moves[i]));
    }
    for(int j=0;j<12;j++){
        large sum=0;
        for(int k=0;k<count;k++) sum+=laws[12*k+j];
        if(sum>UNIT+64) return 0;
    }
    if(*std::max_element(state,state+width)>UNIT) return 0;
    if(!up && !std::is_sorted(state,state+width)) return 0;
    std::vector<u64> padded(width+2*margin,up?UNIT:0);
    std::copy(state,state+width,padded.begin()+margin);
    if(!up) std::fill(padded.begin()+margin+width,padded.end(),state[width-1]);
    for(int x=0;x<width;x++){
        large sums[12]={};
        for(int k=0;k<count;k++){
            const u64 factor=padded[x+margin+moves[k]];
            for(int j=0;j<12;j++) sums[j]+=large(factor)*laws[12*k+j];
        }
        // Each dot product is bounded by (2^42+64)*2^42.
        for(int j=0;j<2;j++){
            auto lo=sums+8*j, hi=sums+(j?12:8);
            values[j*width+x]=u64((*std::max_element(lo,hi)+(up?UNIT-1:0))>>NBIT);
        }
    }
    return 1;
}
