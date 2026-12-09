#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>
using U = std::uint64_t;
static U draw(U& s) {
    U z=(s+=0x9e3779b97f4a7c15ULL);
    z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;
    return z^(z>>31);
}
extern "C" void advance(int n,const int* d,const int* neighbors,int* s,int q,U seed,int budget,int* count) {
    // cur[0..n), best[96..96+n), length,current best, stagnation.
    int* tour=s;int* best=s+96;int& length=s[192];int& value=s[193];int& stale=s[194];
    int pos[96];
    auto positions=[&](){for(int i=0;i<n;i++)pos[tour[i]]=i;};
    positions();
    std::fill_n(count,6,0);
    const int K[5]={4,8,12,20,n-1}, S[5]={1,2,4,8,100000000};
    for(int it=0;it<budget;it++) {
        int u=draw(seed)%n,v=neighbors[(n-1)*u+(draw(seed)%K[q/5])];
        int i=pos[u],j=pos[v];if(i>j)std::swap(i,j);
        ++stale;++count[0];
        if(j-i>1 && !(i==0 && j==n-1)) {
            const int a=tour[i],b=tour[i+1],c=tour[j],e=tour[(j+1)%n];
            const int delta=d[n*a+c]+d[n*b+e]-d[n*a+b]-d[n*c+e];
            ++count[1];count[4]+=4;
            if(delta<0) {
                std::reverse(tour+i+1,tour+j+1);positions();length+=delta;
                ++count[2];stale=0;
                if(length<value){value=length;std::copy_n(tour,n,best);++count[5];}
            }
        }
        if(q%5<4 && stale>=S[q%5]*n) {
            // Four distinct cut edges on the incumbent; reconnect nonadjacent segments.
            std::array<int,4> cuts{};
            for(int k=0;k<4;k++){int z;do{z=1+draw(seed)%(n-1);}while(std::find(cuts.begin(),cuts.begin()+k,z)!=cuts.begin()+k);cuts[k]=z;}
            std::sort(cuts.begin(),cuts.end());
            int t=0;
            auto copy=[&](int i,int j){for(;i<j;i++)tour[t++]=best[i];};
            copy(0,cuts[0]);copy(cuts[2],cuts[3]);copy(cuts[1],cuts[2]);copy(cuts[0],cuts[1]);copy(cuts[3],n);
            positions();length=0;for(int j=0;j<n;j++)length+=d[n*tour[j]+tour[(j+1)%n]];
            stale=0;++count[3];count[4]+=n;
            if(length<value){value=length;std::copy_n(tour,n,best);++count[5];}
        }
    }
}
