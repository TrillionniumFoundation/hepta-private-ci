// Clipped finite-horizon programming. Called with validated, local arrays.
// At each event the lower policy may choose its next grid memory after observing the event.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <vector>
using std::clamp;
using std::max;
using std::min;
using std::vector;
static constexpr double g=15./16.;
static inline int tri(int l,int h) {return h*(h+1)/2+l;}
struct Bracket {int lo,hi; double x;};
struct Atom {
    int next;
    double c;
    vector<Bracket> map;
    Atom(int next_,double r,int n): next(next_),map(n+1) {
        for(int i=0;i<=n;++i) {
            double x=clamp((8.*i/n-4.-r)/g,-4.,4.);
            double p=(x+4.)*(n/8.);
            map[i]={int(floor(p)),int(ceil(p)),x};
        }
        c=r;
    }
};
extern "C" void solve(int T,int S,int n,const int* ptr,const int* succ,const double* reward,
                       double* lower,double* upper,float* policy) {
    const int M=tri(n,n)+1, N=3*S*M;
    vector<double> x(n+1);
    for(int i=0;i<=n;++i)x[i]=8.*i/n-4.;
    vector<vector<Atom>> laws(4*S*3);
    for(int j=0;j<4*S;++j)for(int a=0;a<(j%S?3:1);++a){
        for(int i=ptr[j];i<ptr[j+1];++i)
            laws[3*j+a].emplace_back(succ[i],a?reward[2*i+a-1]:0.,n);
        assert(!laws[3*j+a].empty());
    }
    for(int j=0;j<3*S;++j)for(int h=0;h<=n;++h)for(int l=0;l<=h;++l){
        int p=T*N+j*M+tri(l,h);
        lower[p]=upper[p]=clamp(0.,x[l],x[h]);
    }
    vector<double> lo(M),hi(M);
    for(int t=T-1;t>=0;--t)for(int s=0;s<S;++s)for(int b=0;b<=2;++b) {
        int p=t*N+(s*3+b)*M;
        for(int h=0;h<=n;++h)for(int l=0;l<=h;++l){
            int i=p+tri(l,h);
            lower[i]=upper[i]=clamp(0.,x[l],x[h]);
            policy[i]=2.f;  // stop for rest of horizon
        }
        for(int a=0;a<(b&&s?3:1);++a) {
            const auto& law=laws[3*(t%4*S+s)+a];
            int B=(t%4==3?2:b-(a>0));
            std::fill(lo.begin(),lo.end(),0.);
            std::fill(hi.begin(),hi.end(),0.);
            for(const auto& e:law){
                int base=(t+1)*N+(e.next*3+B)*M;
                auto L=lower+base, U=upper+base;
                for(int h=1;h<=n;++h)for(int l=0;l<h;++l) {
                    const auto A=e.map[l], D=e.map[h];
                    double low=A.x,high=D.x;
                    if(low<high) {
                        for(int v=D.lo;v<=D.hi;++v)
                        for(int u=A.lo;u<=min(A.hi,v);++u){
                            int k=tri(u,v);
                            low=max(low,L[k]-max({0.,x[u]-A.x,x[v]-D.x}));
                            high=min(high,U[k]+max({0.,A.x-x[u],D.x-x[v]}));
                        }
                    }
                    double c=clamp(e.c,x[l],x[h])-g*clamp(0.,A.x,D.x);
                    lo[tri(l,h)]+=c+g*low;
                    hi[tri(l,h)]+=c+g*high;
                }
            }
            for(int h=1;h<=n;++h)for(int l=0;l<h;++l) {
                int k=tri(l,h), i=p+k;
                double val=lo[k]/law.size();
                // Prefer WAIT to STOP on ties. Earlier choices retain later ties.
                if(val>lower[i]+1e-12||(!a&&val>=lower[i])) {
                    lower[i]=val;
                    policy[i]=a==2?-1.f:float(a);
                }
                upper[i]=min(x[h],max(upper[i],hi[k]/law.size()));
                assert(lower[i]<upper[i]+1e-9);
            }
        }
    }
}
