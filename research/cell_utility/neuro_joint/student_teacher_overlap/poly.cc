// Independent block convolution by packing one probability into each base-2^128 digit.
// Repeated squaring constructs the whole finite-horizon law without advancing step by step.
#include <cstdint>
#include <vector>
#include <algorithm>
#include <gmpxx.h>

namespace {
using u64=std::uint64_t;
using wide=__uint128_t;
using Row=std::vector<u64>;
constexpr int BITS=63;
constexpr u64 UNIT=u64(1)<<BITS;

struct Packed {
    int left;
    mpz_class number;

    explicit Packed(const Row& a){
        left=0;
        int right=int(a.size());
        while(left<right && !a[left]) ++left;
        while(left<right && !a[right-1]) --right;
        std::vector<wide> slots(a.begin()+left,a.begin()+right);
        if(!slots.empty())
            mpz_import(number.get_mpz_t(),slots.size(),-1,sizeof(wide),0,0,slots.data());
    }
};

Row convolve(const Row& a,const Row& b){
    int radius=int(a.size())/2;
    Packed x(a);
    mpz_class product;
    int zero=0;
    if(&a==&b){
        product=x.number*x.number;
        zero=2*(x.left-radius);
    } else {
        Packed y(b);
        product=x.number*y.number;
        zero=x.left+y.left-2*radius;
    }
    // Total of every product before rounding is at most 2^126. No inter-digit carry.
    std::size_t count=0;
    std::vector<wide> digits((mpz_sizeinbase(product.get_mpz_t(),2)+127)/128);
    mpz_export(digits.data(),&count,-1,sizeof(wide),0,0,product.get_mpz_t());
    Row out(a.size());
    for(int j=0;j<int(count);j++){
        const int target=zero+j;
        if(-radius<=target && target<=radius) out[target+radius]=u64(digits[j]>>BITS);
    }
    return out;
}
}

extern "C" int power_poly(int radius,const std::uint64_t* law,int n,std::uint64_t* target){
    if(!law || !target || n<1 || n>16384 || radius<1 || radius>(1<<19)) return 0;
    Row base(law,law+2*radius+1);
    wide mass=0;
    for(u64 x:base) mass+=x;
    if(mass>UNIT) return 0;
    Row ans(base.size());
    ans[radius]=UNIT;
    while(n){
        if(n&1) ans=convolve(ans,base);
        n>>=1;
        if(n) base=convolve(base,base);
    }
    std::copy(ans.begin(),ans.end(),target);
    return 1;
}
