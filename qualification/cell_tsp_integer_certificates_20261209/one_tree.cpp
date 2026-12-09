#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <numeric>
using I=std::int64_t;
static constexpr I scale=1024;
extern "C" void optimize(int n,const int* d,int root,I upper,I* out) {
    std::array<I,96> pi{},bestpi{};
    I best=std::numeric_limits<I>::min();int evaluated=0;out[2+n]=0;
    auto weight=[&](int a,int b){return I(d[a*n+b])*scale+pi[a]+pi[b];};
    for(int it=0;it<256;it++) {
        ++evaluated;std::array<I,96> key;std::array<int,96> parent{},degree{},A{},B{};
        std::array<bool,96> used{};used[root]=true;key.fill(std::numeric_limits<I>::max());
        const int first=root==0?1:0;key[first]=0;
        I sum=0;int edges=0;
        for(int k=0;k<n-1;k++) {
            int u=-1;
            for(int j=0;j<n;j++)if(!used[j]&&(u<0||key[j]<key[u]))u=j;
            used[u]=true;sum+=key[u];
            if(u!=first){int v=parent[u];degree[u]++;degree[v]++;A[edges]=u;B[edges++]=v;}
            for(int j=0;j<n;j++)if(!used[j]){
                I w=weight(u,j);if(w<key[j]){key[j]=w;parent[j]=u;}
            }
        }
        int a=-1,b=-1;
        for(int j=0;j<n;j++)if(j!=root) {
            if(a<0||weight(root,j)<weight(root,a)){b=a;a=j;}
            else if(b<0||weight(root,j)<weight(root,b)){b=j;}
        }
        sum+=weight(root,a)+weight(root,b);degree[root]=2;degree[a]++;degree[b]++;
        A[edges]=root;B[edges++]=a;A[edges]=root;B[edges++]=b;
        const I value=sum-2*std::accumulate(pi.begin(),pi.begin()+n,I(0));
        if(value>best){best=value;bestpi=pi;}
        I norm=0;for(int j=0;j<n;j++){I z=degree[j]-2;norm+=z*z;}
        if(norm==0){
            out[2+n]=1;
            for(int j=0;j<n;j++){out[3+n+2*j]=A[j];out[4+n+2*j]=B[j];}
            break;
        }
        if(value>(upper-1)*scale)break;
        const I step=std::max<I>(1,2*(upper*scale-value)/((I(1)<<(it/32))*norm));
        for(int j=0;j<n;j++)pi[j]=std::clamp(pi[j]+step*(degree[j]-2),-(I(1)<<34),I(1)<<34);
    }
    out[0]=best;out[1]=evaluated;std::copy_n(bestpi.begin(),n,out+2);
}
