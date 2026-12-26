// Precompute expected remaining opportunities for each already calibrated threshold.
// The working future teacher is sampled uniformly and independently at each check.
#include <algorithm>
#include <cstdint>
#include <vector>

using U = std::uint32_t;
using Sum = std::uint64_t;
constexpr U unit = U(1)<<23;
constexpr U denom = 132*256*96;

extern "C" int response(int rows, int width, int n, const int32_t* step,
                        const int32_t* cuts, const U* law, U* result) {
    if (n<1 || n>479 || rows<1 || rows>96 || step[0]<=0 || step[0]>=1024 ||
        step[4]>=0 || step[4]<=-4096 || width!=7168+n*step[0]+2) return 1;
    for (int i=1;i<5;i++) if (step[i]>=step[i-1]) return 2;
    for (int i=1;i<=n;i++) if (cuts[i]<0 || cuts[i]>7168) return 3;
    const int pad=step[0], length=width+pad-step[4];
    for (int z=0;z<rows;z++) {
        const U* w=law+5*z;
        const Sum A=w[0], B=w[1], C=w[2], D=w[3], E=w[4];
        if (A+B+C+D+E!=denom) return 4;
        std::vector<U> prev(length),now(length);
        int last=0;
        for (int r=1;r<=n;r++) {
            const U payoff=unit*r;
            std::fill(prev.begin(),prev.begin()+pad+cuts[r]+1,payoff);
            const U* a=prev.data()+pad-step[0];
            const U* b=prev.data()+pad-step[1];
            const U* c=prev.data()+pad-step[2];
            const U* d=prev.data()+pad-step[3];
            const U* e=prev.data()+pad-step[4];
            last=std::max(last,int(cuts[r]))+step[0];
            U* out=now.data()+pad;
            const int start=std::max(0,int(cuts[r])+step[4]+1);
            std::fill(out,out+start,payoff);
            for (int i=start;i<=last;i++) {
                const Sum total=A*a[i]+B*b[i]+C*c[i]+D*d[i]+E*e[i];
                out[i]=U(total/denom);
            }
            std::swap(prev,now);
        }
        std::copy_n(prev.begin()+pad,width,result+width*z);
    }
    return 0;
}
