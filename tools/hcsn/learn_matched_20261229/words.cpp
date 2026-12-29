// pack_weight adds two Q61 arguments and divides by 2^62. Supply the
// same word twice to obtain a Q61 to F32 conversion in the HIA program.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
using U=std::uint64_t;
using I=std::int64_t;
using V=__int128_t;
using Pack=U(*)(U,U,U,U);
static_assert(std::numeric_limits<long double>::digits>=64);
static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
extern "C" int batch(Pack f,const I *q,std::uint32_t *result,int n){
    if(!f||!q||!result||n!=4*3*1025)return -1;
    for(int i=0;i<n;++i){
        if(q[i]<-(I(1)<<61)||q[i]>(I(1)<<61))return -2;
        V value=(V(1)<<64)+q[i];
        U low=U(value)&((U(1)<<24)-1);
        U high=U(value>>24);
        U word=f(low,high,low,high);
        float check=static_cast<float>(std::ldexp(static_cast<long double>(q[i]),-61));
        std::uint32_t ref;
        std::memcpy(&ref,&check,4);
        if(word!=ref)return -3;
        result[i]=static_cast<std::uint32_t>(word);
    }
    return 0;
}

extern "C" double verify(const float* H,const float* W,const float* outputs){
    long double peak=0;
    for(int arm=0;arm<5;++arm){
        for(int j=0;j<3;++j){
            const float* h=H+((arm==4?2:arm)*3+j)*1024;
            const float* w=W+((arm==4?3:arm)*3+j)*1025;
            long double dot=w[1024];
            for(int i=0;i<1024;++i)dot+=static_cast<long double>(w[i])*h[i];
            long double diff=std::abs(dot-outputs[j*5+arm]);
            if(!std::isfinite(diff))return -1;
            if(diff>peak)peak=diff;
        }
    }
    return static_cast<double>(peak);
}
