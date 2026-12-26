// Positive convolution over a finite interval. Discarded coefficients are never added back.
#include <cstdint>
#include <vector>
#include <algorithm>

using u64=std::uint64_t;
using wide=__uint128_t;
constexpr int BITS=62;
constexpr u64 ONE=u64(1)<<BITS;

extern "C" int increment(int size,int terms,const std::int32_t* shifts,
                         const u64* values,u64* mass){
    if(size<1 || size>(1<<20) || terms<1 || terms>128 || !shifts || !values || !mass) return 0;
    wide total=0;
    for(int i=0;i<terms;i++){
        if(shifts[i]<=-size || shifts[i]>=size) return 0;
        total+=values[i];
    }
    if(total>ONE) return 0;
    total=0;
    int begin=size,end=0;
    for(int i=0;i<size;i++){
        total+=mass[i];
        if(mass[i]) {
            begin=std::min(begin,i);
            end=i+1;
        }
    }
    if(total>ONE) return 0;
    std::vector<wide> out(size);
    // Even the sum of all pre-rounding products is at most 2^124.
    for(int k=0;k<terms;k++){
        const int j=shifts[k];
        const int first=std::max(begin,-j);
        const int last=std::min(end,size-j);
        for(int i=first;i<last;i++)
            out[i+j]+=wide(mass[i])*values[k];
    }
    for(int i=0;i<size;i++) mass[i]=u64(out[i]>>BITS);
    return 1;
}
