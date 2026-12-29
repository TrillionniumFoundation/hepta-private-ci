// The only producer of output F32 words in this loop is HIA pack_weight.
// C++ repeats the arithmetic with independent signed 128-bit sums and long double.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
using U=std::uint64_t;
using I=std::int64_t;
using Big=__int128_t;
using Mix=U(*)(const void*,U,const void*,U,void*,U);
using Pack=U(*)(U,U,U,U);
using Six=std::array<U,6>;
constexpr U Q=1ULL<<48;
constexpr U Low=(1ULL<<24)-1;
constexpr Big Sign=Big(1)<<64;
constexpr Big Bound=Big(1)<<61;
static_assert(sizeof(long double)>=10 && std::numeric_limits<long double>::digits>=64);
static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);

bool product(Mix mix,const U* weights,const I* vector,const std::int8_t* signs,Six& out,I& exact){
    std::array<U,24> raw{};
    Big sum=0;
    U total=0;
    for(int j=0;j<12;++j){
        int multiplier=signs?int(signs[j]):1;
        Big value=Big(vector[j])*multiplier;
        U mass=weights[j];
        if(multiplier<-1||multiplier>1||value>Bound||value< -Bound||!mass||mass>Q)return false;
        total+=mass;
        sum+=value*mass;
        Big encoded=Sign+value;
        raw[2*j]=U(encoded);
        raw[2*j+1]=U(encoded>>64);
    }
    if(total!=Q || mix(weights,96,raw.data(),192,out.data(),48)!=0)return false;
    Big shifted=sum+Sign*Q;
    Big remainder=sum<0?-sum:sum;
    Big magnitude=remainder/Q;
    Big residue=remainder%Q;
    if(residue>Q/2||(residue==Q/2&&(magnitude%2)))++magnitude;
    exact=I(sum<0?-magnitude:magnitude);
    Big rounded=Sign+exact;
    return out[0]==(U(shifted)&Low) && out[1]==(U(shifted>>24)&Low) &&
           out[2]==(U(shifted>>48)&Low) && out[3]==U(shifted>>72) &&
           out[4]==(U(rounded)&Low) && out[5]==U(rounded>>24);
}

extern "C" int materialize(Mix mix,Pack pack,int n,int lanes,const I* Ubase,const I* Dbase,
                           const U* fixed,const U* state,const std::int8_t* signs,std::uint32_t* output,I* reference){
    if(!mix||!pack||(n!=1024&&n!=2048&&n!=2560)||lanes!=84)return 1;
    for(int i=0;i<lanes;++i){
        for(int k=0;k<n;++k){
            for(int arm=0;arm<3;++arm){
                Six common{};
                I a=0;
                if(!product(mix,fixed+i*12,Ubase+k*12,nullptr,common,a))return 2;
                int idx=i+arm*lanes;
                Six extra{};
                I b=0;
                if(!product(mix,state+idx*12,Dbase+k*12,signs+idx*12,extra,b))return 3;
                U got=pack(common[4],common[5],extra[4],extra[5]);
                if(got>0xffffffffULL)return 4;
                long double value=std::ldexp(static_cast<long double>(a+b),-62);
                float f=static_cast<float>(value);
                std::uint32_t expected;
                std::memcpy(&expected,&f,4);
                if(got!=expected)return 5;
                reference[idx*n+k]=a+b;
                output[idx*(n+1)+k]=std::uint32_t(got);
            }
        }
        for(int arm=0;arm<3;++arm){
            U bias=pack(0,(1ULL<<40)+(1ULL<<37),0,1ULL<<40);
            if(bias!=0x3f000000ULL)return 6;
            output[(i+arm*lanes)*(n+1)+n]=std::uint32_t(bias);
        }
    }
    return 0;
}
