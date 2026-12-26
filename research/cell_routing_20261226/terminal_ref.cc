#include <algorithm>
#include <cstdint>
#include <cstddef>

namespace {
constexpr int S=8192;
int word(const uint8_t *p) {
    return p[0]+256*p[1];
}

bool wins(int p,int x) {
    if (x<=-S || x>=S) return 2*p>S;
    if (x<=0) return (2*p-S)*S>5*(S-p)*(x+S);
    return p*(7*S+5*x)>6*S*S;
}

uint8_t pick(const uint8_t *p) {
    int a=word(p),b=word(p+2),l=word(p+4)-3*S,h=word(p+6)-3*S;
    int mask=p[8],near=std::clamp(0,l,h);
    if ((mask&1) && wins(S-b,near)) return 4;
    if ((mask&2) && wins(a,near)) return 5;
    if ((mask&1) && (wins(S-a,l) || wins(S-a,h))) return 6;
    if ((mask&2) && (wins(b,l) || wins(b,h))) return 6;
    return 0;
}
}

extern "C" uint64_t terminal(const uint8_t* data,size_t n,uint8_t* dst,size_t cap,
                              uint8_t*,size_t) {
    if (n<2) return 1;
    size_t count=word(data);
    if (!count || n!=2+9*count || cap<count) return 1;
    for (size_t i=0;i<count;++i) {
        auto p=data+2+9*i;
        if (word(p)>word(p+2) || word(p+2)>S || word(p+4)>word(p+6)
                || word(p+6)>6*S || p[8]>3) return 1;
    }
    for (size_t i=0;i<count;++i) dst[i]=pick(data+2+9*i);
    return 0;
}
