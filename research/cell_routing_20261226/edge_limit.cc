#include <algorithm>
#include <cstddef>
#include <cstdint>
extern "C" uint64_t allow(const uint8_t* in,uint64_t n,uint8_t* out,
                          uint64_t cap,void*,uint64_t) {
    if(n<18 || n>65552 || cap<n-16 || in[0]>6) return 1;
    for(size_t j=1; j<17; ++j) if(in[j]>1) return 1;
    for(size_t j=17; j<n; ++j) if(in[j]>=16) return 1;
    int balance=in[0];
    for(size_t j=17; j<n; ++j) {
        balance=std::min(6,balance+1);
        bool yes=in[1+in[j]] && balance>=3;
        balance-=3*yes;
        out[j-16]=yes;
    }
    out[0]=static_cast<uint8_t>(balance);
    return 0;
}
