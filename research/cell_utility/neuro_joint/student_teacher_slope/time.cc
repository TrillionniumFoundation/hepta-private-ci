// Independent forward propagation with a direct score/step double loop and 63 fractional bits.
#include <array>
#include <cstdint>
#include <limits>
namespace {
constexpr int H=7,K=535,R=2*K,L=6*K+1,W=2*K+1;
using u=std::uint64_t;
using wide=__uint128_t;
using byte=std::uint8_t;
constexpr u unit=u(1)<<63;
}
extern "C" int direct(const byte* policy,int length,const u* masses,int count,
                      const byte* order,int steps,u* result,int n){
    if(!policy || !masses || !order || !result || length!=17*W || count!=4*(2*R+1) ||
          steps!=H || n!=H*(2*R+1)+1 || policy[K]!=1) return 1;
    for(int i=0;i<4;i++){
        wide total=0;
        for(int j=0;j<=2*R;j++) total+=masses[i*(2*R+1)+j];
        if(total>unit || total<unit-(2*R+1)) return 2;
    }
    std::array<u,W> alive{};
    std::array<u,2*R+1> halt{};
    u exit=0;
    u sum=0;
    alive[K]=unit;
    for(int t=0;t<H;t++){
        if(order[t]>=4 || alive.front() || alive.back()) return 3;
        const u* law=masses+int(order[t])*(2*R+1);
        std::array<wide,L> accum{};
        for(int i=1;i<2*K;i++) if(alive[i]){
            // Both vectors have nonnegative sum <= 2^63, hence even the whole
            // product has size <= 2^126. No intermediate cell exceeds it.
            for(int j=0;j<=2*R;j++) accum[i+j]+=wide(alive[i])*law[j];
        }
        alive.fill(0);
        halt.fill(0);
        for(int k=0;k<L;k++){
            const int score=k-3*K;
            const u x=u(accum[k]>>63);
            const int state=score< -K?0:score>K?2:policy[(t+1)*W+K+score];
            if(state==2) exit+=x;
            else if(state==0 || (state==1 && t==H-1)) halt[k]+=x;
            else if(state==1 && -K<score && score<K) alive[score+K]=x;
            else return 4;
        }
        u layer=0;
        for(int k=0;k<=2*R;k++){
            layer+=halt[k];
            result[t*(2*R+1)+k]=layer;
        }
        if(halt[0]!=0) return 6;
        sum+=layer;
        wide check=exit+sum;
        for(u v:alive) check+=v;
        if(check>unit || unit-check>u((t+1)*(L+2*R+1))) return 5;
    }
    if(sum+exit>unit) return 7;
    result[n-1]=unit-exit-sum;
    return 0;
}
