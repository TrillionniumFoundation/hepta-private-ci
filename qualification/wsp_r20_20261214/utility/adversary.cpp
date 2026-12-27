// Directed integer upper bound for the rectangular contamination game.
// Unit 2^-24 bp. Each input atom is rounded upward, retaining its event index.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>
using namespace std;
using I=int64_t;
constexpr I K=4LL<<24;
constexpr I DEN=10000;
static inline int addr(int a,int b){return b*(b+1)/2+a;}
static inline I up(I x,I y){return x/y+(x%y>0);}
struct Map { I a; int lo,hi; };
struct Atom {
    I r;
    int s;
    vector<Map> m;
    Atom(I R,int S,int n,I step):r(R),s(S),m(n+1){
        for(int j=0;j<=n;++j){
            I a=16*(step*j-K-r);
            I y=clamp(a,-15*K,15*K)+15*K;
            m[j]={y-15*K,int(y/(step*15)),int(up(y,step*15))};
        }
    }
};
extern "C" void robust(int T,int S,int n,int eps,const int* ptr,const int* succ,const I* rew,I* result) {
    assert(eps>=0 && eps<=DEN && T>0 && T<=40 && S==9 && n>=2 && n<=128 && 2*K%n==0);
    const I step=2*K/n;
    const int M=addr(n,n)+1,N=3*S*M;
    vector<I> z(n+1),init(M),L(N),U(N),sum(M),worst(M);
    for(int i=0;i<=n;++i)z[i]=step*i-K;
    for(int h=0;h<=n;++h)for(int l=0;l<=h;++l)
        init[addr(l,h)]=clamp(I(0),z[l],z[h]);
    for(int i=0;i<N;++i)L[i]=init[i%M];
    vector<vector<Atom>> laws(12*S);
    for(int j=0;j<4*S;++j)for(int a=0;a<(j%S?3:1);++a){
        assert(0<ptr[j+1]-ptr[j] && ptr[j+1]-ptr[j]<=305);
        for(int i=ptr[j];i<ptr[j+1];++i){
            I r=a?rew[2*i+a-1]:0;
            assert(r>=-2*K && r<=2*K && 0<=succ[i] && succ[i]<S);
            laws[3*j+a].emplace_back(r,succ[i],n,step);
        }
    }
    for(int t=T-1;t>=0;--t){
        for(int s=0;s<S;++s)for(int b=0;b<3;++b){
            I* best=U.data()+(3*s+b)*M;
            copy(init.begin(),init.end(),best);
            for(int a=0;a<(s&&b?3:1);++a){
                const auto& law=laws[3*(t%4*S+s)+a];
                int B=t%4==3?2:b-(a>0);
                fill(sum.begin(),sum.end(),0);
                fill(worst.begin(),worst.end(),16*K);
                for(const auto& e:law){
                    I* tail=L.data()+(3*e.s+B)*M;
                    for(int h=1;h<=n;++h)for(int l=0;l<h;++l){
                        auto A=e.m[l],D=e.m[h];
                        I val=16*z[h];
                        if(16*(z[l]-e.r)>=15*K) val=16*z[l];
                        else if(16*(z[h]-e.r) > -15*K){
                            for(int v=D.lo;v<=D.hi;++v)
                            for(int u=A.lo;u<=min(A.hi,v);++u)
                                val=min(val,16*e.r+15*tail[addr(u,v)]+max({I(0),A.a-15*z[u],D.a-15*z[v]}));
                        }
                        assert(val>=16*z[l]&&val<=16*z[h]);
                        int k=addr(l,h);
                        sum[k]+=val; worst[k]=min(worst[k],val);
                    }
                }
                I m=I(law.size());
                for(int h=1;h<=n;++h)for(int l=0;l<h;++l){
                    int k=addr(l,h);
                    I value=up((DEN-eps)*sum[k]+eps*m*worst[k],16*m*DEN);
                    best[k]=max(best[k],value);
                    if(l==0 && h==n) result[((t*S+s)*3+b)*3+a]=value;
                }
            }
        }
        L.swap(U);
    }
}
