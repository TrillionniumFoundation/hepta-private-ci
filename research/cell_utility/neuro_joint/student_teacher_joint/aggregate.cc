// Aggregate two-panel likelihood cells with integer rounding towards smaller masses.
#include <cmath>
#include <cstdint>

namespace {
using u64=std::uint64_t;
using wide=__uint128_t;
constexpr int R=4096;
constexpr u64 S=u64(1)<<62;
constexpr u64 CUT=u64(1)<<40;
static u64 product(const u64* a,const u64* b) {
    wide t=0;
    for(int i=0;i<4;i++) t+=wide(a[i])*b[i];
    return u64(t>>62);
}
}

extern "C" int aggregate(int n,const u64* left,const u64* right,const u64* second,
                         const u64* grid,u64* output) {
    if(n<1 || n>20825 || !left || !right || !second || !grid || !output) return 0;
    for(int i=0;i<2*R;i++) if(!grid[i] || grid[i]>=grid[i+1]) return 0;
    wide a=0,b=0,columns[4]{};
    for(int j=0;j<4*n;j++){
        a+=left[j];b+=right[j];columns[j%4]+=second[j];
    }
    if(a>S || b>S) return 0;
    for(auto x:columns) if(x>S) return 0;
    const double inverse=1.0/std::log1p(1.0/256.0);
    for(int i=0;i<n;i++){
        const auto x=left+4*i,y=right+4*i;
        for(int j=0;j<n;j++){
            const auto z=second+4*j;
            u64 p=product(x,z),q=product(y,z);
            int bucket=2*R;
            if(p && q){
                const wide level=wide(CUT)*q;
                if(wide(grid[0])*p<=level && level<wide(grid[2*R])*p){
                    int t=int(std::floor(std::log(double(q)/double(p))*inverse))+R;
                    if(t<0) t=0;
                    if(t>=2*R) t=2*R-1;
                    while(t>0 && wide(grid[t])*p>level) --t;
                    while(t<2*R-1 && wide(grid[t+1])*p<=level) ++t;
                    if(wide(grid[t])*p>level || wide(grid[t+1])*p<=level) return 0;
                    bucket=t;
                }
            }
            output[3*bucket]+=p;
            output[3*bucket+1]+=q;
            ++output[3*bucket+2];
        }
    }
    return 1;
}
