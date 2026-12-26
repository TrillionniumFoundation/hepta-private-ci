// Each call uses only the receiver's own symbol, the peer histogram ID and the published bitset.
#include <cstdint>

namespace {
constexpr int square(int v) {return v*(v+1)/2;}
constexpr int cube(int v) {return v*(v+1)*(v+2)/6;}

template<int (*binom)(int)>
static int invert(int value,int total) {
    int a=0,b=total+1;
    while (b-a>1) {
        const int middle=(a+b)/2;
        if (binom(middle)<=value) a=middle;
        else b=middle;
    }
    return a;
}
}

extern "C" int choose(const std::uint16_t* peers,const std::uint8_t* own,int n,
                      const std::uint8_t* bits,int width,std::uint16_t* ids,std::uint8_t* enabled) {
    if (!peers || !own || !bits || !ids || !enabled || n<1 || width!=2604 || bits[2603]>1) return 1;
    for (int i=0;i<n;i++) {
        if (peers[i]>=19600 || own[i]>=4) return 2;
        const int c=invert<cube>(peers[i],47);
        const int rest=peers[i]-cube(c);
        const int b=invert<square>(rest,c);
        const int a=rest-square(b);
        if (a>b || b>c || c>47) return 3;
        const int k=a+(own[i]<1)+square(b+(own[i]<2))+cube(c+(own[i]<3));
        if (k<0 || k>=20825) return 4;
        ids[i]=std::uint16_t(k);
        enabled[i]=std::uint8_t((bits[k/8]>>(k%8))&1);
    }
    return 0;
}
