// Exhaust every residue and signed observation, including unattainable states.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
using U = std::uint64_t;
using S = std::int64_t;
extern "C" U pulse_issue(U,U,U);
extern "C" U pulse_step(U,U,U);
extern "C" U pulse_resolve(U);
constexpr S M=1088, MID=S(1)<<50;
constexpr U BAD=~U(0);
int main(){
    S n=0,m=0,b=0;
    for (S bits=1;bits<=11;++bits) {
        S k=(1<<bits)-1;
        for (S a=0;a<2*M;++a) for (S x=-M;x<=M;++x) {
            U raw=pulse_issue(a,x+M,k);
            if (raw==BAD) return 1;
            S j=raw/4096,r=raw%4096;
            if (j>k || r>=2*M || a-M+x*k!=M*(2*j-k)+r-M) return 2;
            ++n;
        }
        for (S j=0;j<=k;++j) {
            for (S y: {S(0),k-1,k,MID-1,MID,2*MID-k,2*MID}) {
                S next=y+2*j-k;
                U expect=(next<0 || next>2*MID) ? BAD : U(next);
                if (pulse_step(y,j,k)!=expect) return 3;
                ++m;
            }
        }
    }
    for (S z=-4096;z<=4096;++z) {
        U got=pulse_resolve(MID+z);
        bool no=M*z+(M-1)<=0,yes=M*z-M>0;
        if (got!=(yes ? 1 : no ? 0 : 2)) return 4;
        ++b;
    }
    if (pulse_issue(2176,1,1)!=BAD || pulse_issue(0,2177,1)!=BAD ||
        pulse_issue(0,0,0)!=BAD || pulse_issue(2175,2176,2048)!=BAD ||
        pulse_step(MID,2,1)!=BAD || pulse_step(2*MID+1,1,1)!=BAD ||
        pulse_step(MID,0,0)!=BAD || pulse_step(MID,0,2048)!=BAD ||
        pulse_resolve(2*MID+1)!=BAD) return 5;
    std::printf("{\"issued\":%lld,\"stepped\":%lld,\"resolved\":%lld,\"rejected\":9}\n",
                (long long)n,(long long)m,(long long)b);
}
