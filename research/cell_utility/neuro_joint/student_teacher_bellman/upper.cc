// Independent, outward-rounded upper recursion. Work in probability units 2^-46.
// The left overhang uses a fixed supermartingale bound. The right one is set to one.
#include <cstdint>
#include <algorithm>
#include <vector>

namespace {
using word=std::uint64_t;
using wide=__uint128_t;
constexpr word ONE=word(1)<<46;
}

extern "C" int raise_tail(int side,int width,int count,const std::int32_t* move,
                           const word* laws,word floor,word* buffer){
    if((side!=75 && side!=95) || !move || !laws || !buffer || !floor || floor>=ONE ||
       count<1 || count>64 || width<3 || width>1000000 || buffer[0]<floor ||
       buffer[width-1]>ONE || !std::is_sorted(buffer,buffer+width)) return 0;
    int margin=0;
    for(int i=0;i<count;i++){
        if(move[i]<=-width || move[i]>=width) return 0;
        margin=std::max(margin,std::max(move[i],-move[i]));
    }
    std::vector<word> prev(width+2*margin,ONE);
    std::fill_n(prev.begin(),margin,floor);
    std::copy(buffer,buffer+width,prev.begin()+margin);
    std::vector<wide> no(width),yes(width),one(width);
    for(int j=0;j<12;j++){
        std::fill(one.begin(),one.end(),0);
        wide total=0;
        for(int i=0;i<count;i++){
            const word factor=laws[j*count+i];
            total+=factor;
            if(total>ONE+64) return 0;
            if(!factor) continue;
            const word* future=prev.data()+margin+move[i];
            for(int x=0;x<width;x++) one[x]+=wide(future[x])*factor;
        }
        if(total<ONE) return 0;
        auto& best=j<8?no:yes;
        for(int x=0;x<width;x++) best[x]=std::max(best[x],one[x]);
    }
    for(int x=0;x<width;x++){
        wide mix=(100-side)*no[x]+side*yes[x];
        wide extreme=100*(side==75?no[x]:yes[x]);
        const wide den=100*ONE;
        // Both numerators < 100*(2^46+64)*2^46.
        word bound=word((std::max(mix,extreme)+den-1)/den);
        buffer[x]=std::min(bound,ONE);
    }
    return 1;
}
