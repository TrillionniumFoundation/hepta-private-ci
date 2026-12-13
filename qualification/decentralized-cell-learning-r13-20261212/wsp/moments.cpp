// Exact incidence counts for all square-free monomials of degree 0 to 4.
// Local research extension. Caller supplies validated contiguous event arrays.
#include <array>
#include <cstdint>
#include <algorithm>
namespace {
constexpr int D=61, Q=27;
constexpr int choose(int n,int k){
    int v=1;
    for(int i=1;i<=k;i++)v=v*(n-i+1)/i;
    return v;
}
constexpr int O2=1+D, O3=O2+choose(D,2), O4=O3+choose(D,3), S=O4+choose(D,4);
constexpr int P=1+D+choose(D,2);
constexpr int T=S+P*Q;
struct Layout{
    int a[P]{}, b[P]{}, id[D][D]{}, table[5][D]{};
    Layout(){
        for(int r=0;r<=4;r++)for(int i=0;i<D;i++)table[r][i]=choose(i,r);
        int v=0;
        for(;v<D;v++)a[v]=b[v]=v;
        a[v]=b[v]=-1; v++;
        for(int i=0;i<D;i++)for(int j=i+1;j<D;j++,v++){
            a[v]=i; b[v]=j; id[i][j]=v;
        }
    }
    int rank(int p,int q)const{
        int v[4]={a[p],b[p],a[q],b[q]};
        if(v[0]>v[2])std::swap(v[0],v[2]);
        if(v[1]>v[3])std::swap(v[1],v[3]);
        if(v[1]>v[2])std::swap(v[1],v[2]);
        int r=0,x=0,last=-1;
        const int O[]={0,1,O2,O3,O4};
        for(int k:v)if(k>last){
            x+=table[++r][k]; last=k;
        }
        return O[r]+x;
    }
};
const Layout L{};
}
extern "C" int width(){return T;}
extern "C" void apply(int32_t* cache,const uint8_t* X,const uint8_t* y,int n,int sign){
    int f[D];
    for(int z=0;z<n;z++){
        auto x=X+z*D;
        auto h=cache+T*x[47];
        auto c=h+S+y[z];
        int u=0;
        for(int k=0;k<D;k++)if(x[k])f[u++]=k;
        h[0]+=sign;c[D*Q]+=sign;
        for(int i=0;i<u;i++){
            int a=f[i];h[1+a]+=sign;c[Q*a]+=sign;
            for(int j=i+1;j<u;j++){
                int b=f[j];int t=a+L.table[2][b];
                h[O2+t]+=sign;c[Q*L.id[a][b]]+=sign;
                for(int k=j+1;k<u;k++){
                    int w=t+L.table[3][f[k]];h[O3+w]+=sign;
                    for(int l=k+1;l<u;l++)h[O4+w+L.table[4][f[l]]]+=sign;
                }
            }
        }
    }
}
extern "C" void gram(const int32_t* cache,const int32_t* ids,int n,double* out){
    for(int i=0;i<n;i++)for(int j=0;j<=i;j++){
        double t=cache[L.rank(ids[i],ids[j])];
        out[n*i+j]=t;out[n*j+i]=t;
    }
}
