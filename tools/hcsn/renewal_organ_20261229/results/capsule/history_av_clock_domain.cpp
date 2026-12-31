// Cover every nonzero ternary prefix up to sign symmetry. Keep only near-threshold words.
#include <array>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include "clock_coeffs.hpp"

using U=std::uint64_t;
struct Cell{double a,b,u,v,w,z;}; // fast ready pair; slow ready pair; slow boundary pair
struct Row{U n=0,near=0,high=0,zero=0;};
std::array<Row,22> rows;
std::FILE *file;
int limit;
U written=0;

template<int X> inline Cell advance(const Cell& s){
    constexpr auto& f=bank[X+1][0];
    constexpr auto& l=bank[X+1][1];
    return {f[3][0]*s.a+f[4][0],f[3][1]*s.b+f[4][1],
            l[3][0]*s.u+l[4][0],l[3][1]*s.v+l[4][1],
            (l[0][0]*s.w+l[1][0]*s.u)+l[2][0],
            (l[0][1]*s.z+l[1][1]*s.v)+l[2][1]};
}

inline double head(const Cell& s){
    const double z=(-(s.a-s.b)-.375*(s.w-s.z))-.75*(s.u-s.v);
    return (4.*4096.)*z;
}

inline void check(const Cell& s,int t,U code){
    auto& row=rows[t];
    ++row.n;
    double v=head(s);
    const double y=std::nearbyint(v);
    row.high+=y>0;
    row.zero+=y==0;
    if(std::fabs(v-y)>=edge[t]){
        if(!(v>=-65536. && v<=65536.) || ++written>1500000 ||
           std::fwrite(&code,sizeof(code),1,file)!=1)std::abort();
        ++row.near;
    }
}

// Digits 0,1,2 mean neutral, positive, negative. Leading sentinel one.
void walk(const Cell& s,int t,U code){
    check(s,t,code);
    if(t>=limit)return;
    walk(advance<0>(s),t+1,3*code);
    walk(advance<1>(s),t+1,3*code+1);
    walk(advance<-1>(s),t+1,3*code+2);
}

int main(int argc,char** argv){
    static_assert(std::numeric_limits<double>::is_iec559 && sizeof(double)==8);
    if(argc!=3 || std::fesetround(FE_TONEAREST)!=0)return 2;
    limit=std::atoi(argv[1]);
    if(limit<1 || limit>21)return 3;
    file=std::fopen(argv[2],"wbx");
    if(!file)return 4;
    Cell s{.5,.5,.5,.5,.5,.5};
    U prefix=1;
    // Neutral prefixes have no effect on the readout but change individual states.
    for(int j=1;j<=limit;++j){
        walk(advance<1>(s),j,3*prefix+1);
        s=advance<0>(s);
        if(head(s)!=0.)return 5;
        prefix*=3;
    }
    if(std::fclose(file))return 6;
    U pow=1;
    for(int t=1;t<=limit;++t){
        pow*=3;
        auto& r=rows[t];
        if(r.n!=(pow-1)/2)return 7;
        std::printf("%d %llu %llu %llu %llu\n",t,(unsigned long long)r.n,
                 (unsigned long long)r.near,(unsigned long long)r.high,(unsigned long long)r.zero);
    }
    return 0;
}
