// Directed integer upper bound for the rectangular contamination game.
// Unit 2^-24 bp. Each input atom is rounded upward, retaining its event index.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>
using namespace std;
using I=int64_t;
constexpr I K=4LL<<24;
constexpr I DEN=1000000;
static inline I up(I x,I y){return x/y+(x%y>0);}
struct Map {int lo;};
struct Atom {
    I r;
    int s;
    vector<Map> m;
    Atom(I R,int S,int n,I step):r(R),s(S),m(n+1){
        for(int j=0;j<=n;++j){
            I a=16*(step*j-K-r);
            I y=clamp(a,-15*K,15*K)+15*K;
            m[j]={int(y/(step*15))};
        }
    }
};
extern "C" void thin(int T,int S,int n,int eps,const int* ptr,const int* succ,const I* rew,I* result) {
    assert(eps>=0 && eps<=DEN && T>0 && T<=40 && S==9 && n>=2 && n<=16384 && 2*K%n==0);
    const I step=2*K/n;
    const int M=n+1,N=3*S*M;
    vector<I> z(n+1),init(M),L(N),U(N),sum(M),worst(M);
    for(int i=0;i<=n;++i)z[i]=step*i-K;
    for(int l=0;l<=n;++l)init[l]=max(I(0),z[l]);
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
                    for(int k=0;k<=n;++k){
                        I L=16*(z[k]-e.r);
                        I val;
                        if(L>=15*K) val=16*z[k];
                        else if(L<=-15*K) val=min(16*K,16*e.r+15*tail[0]);
                        else {
                            const int p=e.m[k].lo;
                            I at=15*z[p],y=15*tail[p];
                            I u=min(15*tail[p+1],L+up((15*K-L)*(y-at),15*K-at));
                            val=min(16*K,16*e.r+u);
                        }
                        assert(16*z[k]<=val&&val<=16*K);
                        sum[k]+=val;
                        worst[k]=min(worst[k],val);
                    }
                }
                I m=I(law.size());
                for(int k=0;k<=n;++k){
                    I value=up((DEN-eps)*sum[k]+eps*m*worst[k],16*m*DEN);
                    best[k]=max(best[k],value);
                    if(k==0) result[((t*S+s)*3+b)*3+a]=value;
                }
            }
        }
        L.swap(U);
    }
}
