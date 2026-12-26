#include <array>
#include <algorithm>
#include <cstdint>
#include <vector>
#include <cstddef>

namespace {
using Kernel=uint64_t (*)(const uint8_t*,size_t,uint8_t*,size_t,uint8_t*,size_t);
constexpr int S=8192,R=4*(S+1);
int64_t u(int r,int x) { return r-5*std::max(0,x-r); }
void store(uint8_t* q,int x) {
    q[0]=x&255;
    q[1]=x>>8;
}
}

extern "C" int exhaust(Kernel apply,int first,int last,uint64_t* tab) {
    if (first<0 || first>=last || last>6*S+1) return 1;
    std::vector<uint8_t> input(2+9*R),dst(R+2);
    std::array<uint8_t,32> scratch{};
    store(input.data(),R);
    std::fill(tab,tab+12,0);
    for (int y=first;y<last;++y) {
        for (int j=0;j<R;++j) {
            uint8_t* row=input.data()+2+9*j;
            int p=j/4;
            store(row,p);
            store(row+2,p);
            store(row+4,y);
            store(row+6,y);
            row[8]=j%4;
        }
        std::fill(dst.begin(),dst.end(),255);
        if (apply(input.data(),input.size(),dst.data()+1,R,scratch.data(),scratch.size())) return 2;
        if (dst.front()!=255 || dst.back()!=255) return 3;
        int x=y-3*S;
        auto a=u(S,x),b=u(0,x),c=u(-S,x);
        for (int p=0;p<=S;++p) {
            int64_t left=(S-p)*a+p*c;
            int64_t right=p*a+(S-p)*c;
            for (int mask=0;mask<4;++mask) {
                int expected=0;
                if ((mask&1) && left>S*b) expected=4;
                if ((mask&2) && right>S*b) expected=5;
                if (dst[1+4*p+mask]!=expected) return 4;
                ++tab[3*mask+(expected==0?0:expected-3)];
            }
        }
    }
    for (auto c:scratch) if (c) return 5;
    return 0;
}
