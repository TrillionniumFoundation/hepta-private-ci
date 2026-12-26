// Partition on min(P,Q)/max(P,Q). Invert the likelihood orientation on the right half.
#include <algorithm>
#include <cstdint>
using U=std::uint64_t;
using V=__uint128_t;
constexpr U S=U(1)<<63;
constexpr unsigned R=11264;

extern "C" int bins(unsigned n,const U* factors,const U* board,const U* edge,U* summary){
    if(!n || n>20825 || !factors || !board || !edge || !summary) return -1;
    if(edge[0]!=S || edge[R]!=1 || !std::is_sorted(edge,edge+R+1,[](U a,U b){return a>b;})) return -2;
    V mass[6]{};
    for(unsigned k=0;k<n;k++){
        for(unsigned z=0;z<8;z++) mass[z/4]+=factors[8*k+z];
        for(unsigned z=0;z<4;z++) mass[2+z]+=board[4*k+z];
    }
    for(V w:mass) if(w>S) return -3;
    for(unsigned k=0;k<n;k++){
        const U* x=factors+8*k;
        for(unsigned l=0;l<n;l++){
            const U* y=board+4*l;
            V first=0,second=0;
            for(unsigned z=0;z<4;z++){
                first+=V(x[z])*y[z];
                second+=V(x[z+4])*y[z];
            }
            U p=U(first>>63),q=U(second>>63);
            unsigned rev=unsigned(p<q);
            U a=std::max(p,q),b=std::min(p,q);
            unsigned j=0;
            if(b){
                unsigned lo=0,hi=R;
                V target=V(b)*S;
                while(lo+1<hi){
                    unsigned mid=(lo+hi)/2;
                    if(V(edge[mid])*a<=target) hi=mid;
                    else lo=mid;
                }
                j=hi;
                if(edge[lo]<=edge[hi] || target<V(edge[hi])*a || target>V(edge[lo])*a) return -4;
            }
            U* dst=summary+3*((R+1)*rev+j);
            dst[0]+=a;
            dst[1]+=b;
            ++dst[2];
        }
    }
    return 0;
}
