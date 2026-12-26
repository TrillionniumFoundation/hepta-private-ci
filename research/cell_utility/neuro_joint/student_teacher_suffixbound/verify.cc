// Verify the finite range on *exactly* its requested interval. All output cells use
// a complete input neighborhood. Inputs and outputs have 48 fractional bits.
#include <cstdint>
#include <algorithm>
#include <vector>

using u64=std::uint64_t;
using wide=__uint128_t;
constexpr u64 UNIT=u64(1)<<48;

extern "C" int to_next(int count,int width,int length,const std::int32_t* offsets,
                        const u64* coeff,const u64* source,u64* result){
    if(!offsets || !coeff || !source || !result || count<1 || count>64 ||
       length<1 || length>1000000 || width<1 || width>length ||
       *std::max_element(source,source+length)>UNIT) return 0;
    for(int i=0;i<count;i++) if(offsets[i]<0 || offsets[i]>length-width) return 0;
    std::vector<wide> buffer(width);
    std::fill(result,result+width,0);
    for(int law=0;law<12;law++){
        std::fill(buffer.begin(),buffer.end(),0);
        const u64* weights=coeff+law*(count+1);
        wide sum=0;
        for(int i=0;i<count;i++){
            const u64 weight=weights[i];
            sum+=weight;
            if(sum>UNIT+64) return 0;
            const u64* src=source+offsets[i];
            if(weight) for(int j=0;j<width;j++) buffer[j]+=wide(src[j])*weight;
        }
        if(weights[count]>UNIT) return 0;
        // Even after the total-variation residual this is less than 2^98.
        const wide extra=wide(UNIT)*weights[count]+UNIT-1;
        for(int j=0;j<width;j++)
            result[j]=std::max(result[j],std::min(UNIT,u64((buffer[j]+extra)>>48)));
    }
    return 1;
}
