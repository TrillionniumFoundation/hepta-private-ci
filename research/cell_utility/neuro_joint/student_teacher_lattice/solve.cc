// Maximum over eight boundary laws, evaluated only over the reachable distance range.
#include <algorithm>
#include <cstdint>
#include <vector>

using T = std::uint64_t;
constexpr T unit = T(1)<<54;

extern "C" int risk(int n, int width, const int32_t* step, const int32_t* cut, T* output, T* count) {
    if (n<1 || n>511 || step[0]<=0 || step[0]>=2048 || step[4]>=0 || step[4]<=-32768) return 1;
    for (int j=1;j<5;j++) if (step[j]>=step[j-1]) return 2;
    int maximum=0;
    for (int r=1;r<=n;r++) {
        if (cut[r]<0 || cut[r]>65536) return 3;
        maximum=std::max(maximum,int(cut[r]))+step[0];
    }
    if (width!=maximum+2) return 4;
    const int pad=step[0], size=width+pad-step[4];
    std::vector<T> prev(size), now(size);
    int last=0;
    T operations=0;
    for (int r=1;r<=n;r++) {
        last=std::max(last,int(cut[r]))+pad;
        std::fill(prev.begin(),prev.begin()+pad+cut[r]+1,unit);
        T before=unit;
        for (int i=pad;i<=pad+last;i++) {
            const T e=prev[i-step[4]];
            const T a=94*prev[i-step[0]];
            const T b=95*prev[i-step[1]]-e;
            const T c=96*prev[i-step[2]]-2*e;
            const T d=98*prev[i-step[3]]-4*e;
            const T u=std::max(std::max(2*a,a+b),2*c);
            const T risk=(96*e+b+u+std::max(a+u,3*d)+659)/660;
            if (risk>before) return 5;
            now[i]=before=risk;
        }
        operations+=last+1;
        std::swap(prev,now);
    }
    std::copy_n(prev.begin()+pad,width,output);
    *count=operations;
    return 0;
}
