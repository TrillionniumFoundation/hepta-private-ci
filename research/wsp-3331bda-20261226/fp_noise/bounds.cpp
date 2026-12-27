// Dyadic row-stochastic enclosures for a 31+2 finite renewal chain.
// Fixed-size kernels, no model values. Compile as C++20 (signed right shift rounds down).
#include <algorithm>
#include <cstdint>
#include <cassert>
#include <array>
#include <limits>
#include <cstdlib>
using Z=std::int64_t;
using Wide=__int128_t;
constexpr int BITS=50,N=33,H=48;
constexpr Z S=Z(1)<<BITS;
struct I { Z lo,hi; };
static_assert(sizeof(I)==16);

static Z rounded(Wide x, bool upper) {
    Wide y=(x+(upper?S-1:0))>>BITS;
    assert(y>=std::numeric_limits<Z>::min() && y<=std::numeric_limits<Z>::max());
    return Z(y);
}
static Z endpoint(I z,bool upper) { return upper?z.hi:z.lo; }
static I operator+(I a,I b) { return {a.lo+b.lo,a.hi+b.hi}; }
static I operator-(I a) {return {-a.hi,-a.lo};}
static I product(I a,I b) {
    Wide x=Wide(a.lo)*b.lo,y=Wide(a.lo)*b.hi,z=Wide(a.hi)*b.lo,t=Wide(a.hi)*b.hi;
    return {rounded(std::min({x,y,z,t}),false),rounded(std::max({x,y,z,t}),true)};
}
static Z mix(Z a,Z b,I p,bool upper) {
    Z d=b-a;
    return a+rounded(Wide(d)*endpoint(p,upper==(d>=0)),upper);
}
static Z clamp(Z v) {return std::clamp(v,Z(0),S);}
using Table=I[N][N];

extern "C" void kernels(const I* coef,const I (*weights)[4],Table* out) {
    for(int d=0;d<3;d++) {
        I active=coef[0],reset=coef[1],right=coef[d+2];
        for(int side=0;side<2;side++){
            const bool up=side;
            Z a[N][N]={},b[N][N]={};
            for(int i=0;i<N;i++) a[i][i]=S;
            auto cur=a;
            auto next=b;
            Wide total[4][N][N]={};
            for(int n=0;n<=448;n++) {
                for(int duration=0;duration<4;duration++) {
                    Z mass=endpoint(weights[n][duration],up);
                    if (!mass) continue;
                    for(int i=0;i<N;i++) for(int j=0;j<N;j++)
                        total[duration][i][j]+=Wide(mass)*cur[i][j];
                }
                if(n==448) break;
                // Convex combinations are monotone in the input probabilities.
                for(int i=0;i<31;i++) {
                    int left=i?i-1:31, r=i==30?32:i+1;
                    for(int j=0;j<N;j++) {
                        Z neighbor=mix(cur[left][j],cur[r][j],right,up);
                        next[i][j]=mix(cur[i][j],neighbor,active,up);
                    }
                }
                // Summation by parts on the truncated Gaussian CDF.
                for(int s=0;s<2;s++) for(int j=0;j<N;j++) {
                    Wide value=Wide(cur[30][j])*S;
                    for(int k=0;k<30;k++) {
                        Z diff=cur[k][j]-cur[k+1][j];
                        value+=Wide(diff)*endpoint(coef[5+30*s+k],up==(diff>=0));
                    }
                    Z landed=clamp(rounded(value,up));
                    next[31+s][j]=mix(cur[31+s][j],landed,reset,up);
                }
                std::swap(cur,next);
            }
            for(int t=0;t<4;t++) for(int i=0;i<N;i++) for(int j=0;j<N;j++) {
                auto& x=out[3*t+d][i][j];
                Z val=clamp(rounded(total[t][i][j],up)+Z(up)); // upper tail < 1/S
                if(up) x.hi=val;
                else x.lo=val;
            }
        }
    }
}

// Exact linear optimization over the interval row intersected with the simplex.
static void expect(const Table& P,const I* vec,I* result) {
    for(int side=0;side<2;side++) {
        const bool upper=side;
        Z value[N];
        int order[N];
        for(int k=0;k<N;k++) { value[k]=endpoint(vec[k],upper); order[k]=k; }
        std::sort(order,order+N,[&](int a,int b){return upper?value[a]>value[b]:value[a]<value[b];});
        for(int i=0;i<N;i++) {
            Z remaining=S;
            Wide dot=0;
            for(int j=0;j<N;j++) {
                Z v=P[i][j].lo;
                dot+=Wide(v)*value[j];
                remaining-=v;
            }
            assert(remaining>=0);
            for(int k=0;k<N && remaining;k++) {
                int j=order[k];
                Z step=std::min(remaining,P[i][j].hi-P[i][j].lo);
                dot+=Wide(step)*value[j];
                remaining-=step;
            }
            assert(!remaining);
            if(upper) result[i].hi=rounded(dot,true);
            else result[i].lo=rounded(dot,false);
        }
    }
}

static I ratio(I a,I positive,Z limit=S) {
    assert(positive.lo>0);
    auto floor_div=[](Wide x,Z y) {return x<0?-((-x+y-1)/y):x/y;};
    auto narrow=[&](Wide x) {return Z(std::clamp(x,-Wide(limit),Wide(limit)));};
    return {narrow(floor_div(Wide(a.lo)*S,(a.lo<0)?positive.lo:positive.hi)),
            narrow(-floor_div(-Wide(a.hi)*S,(a.hi<0)?positive.hi:positive.lo))};
}

// exp(-x/32) by a degree-20 Taylor enclosure followed by six squarings.
static Z tanh_bound(Z x,bool up) {
    if(x<0) return -tanh_bound(-x,!up);
    if(x>=20*S) return up?S:S-1;
    I h{S,S};
    for(int j=20;j>=1;j--) {
        Wide divisor=Wide(32)*S*j;
        assert(h.lo>=0);
        h=I{S-Z((Wide(x)*h.hi+divisor-1)/divisor),S-Z(Wide(x)*h.lo/divisor)};
    }
    h.lo-=1; // remainder at most 1/21!
    for(int j=0;j<6;j++) h=product(h,h);
    auto t=ratio(I{S-h.hi,S-h.lo},I{S+h.lo,S+h.hi});
    return clamp(endpoint(t,up));
}

extern "C" void enclose_tanh(const I* x,I* y,int n) {
    for(int i=0;i<n;i++) y[i]={tanh_bound(x[i].lo,false),tanh_bound(x[i].hi,true)};
}

extern "C" int policy(const Table* tables,const I (*w)[85],const I* b,
                      const I (*v)[48],const I* c,const Z* schedule,const I* pub,
                      const I (*emit)[2],const Z* center,I* scores) {
    int tick=int(schedule[6]);
    int prior=int(schedule[7]);
    I result[H]={};
    // Column H gives the likelihood denominator and is independent of the selected shifts.
    I denominator{0,0};
    for(int col=H;col>=0;col--) {
        I now[N]={},scratch[N]={};
        auto f=now;
        auto z=scratch;
        if(col==H) for(int s=0;s<N;s++) f[s]=I{S,S};
        for(int t=6;t>=0;t--) {
            if(col<H) {
                if(t==tick) {
                    for(int s=0;s<N;s++) f[s]=f[s]+w[col][43+s]+I{-center[col],-center[col]};
                }
                for(int h=0;h<3;h++) {
                    int due=h==2?6:std::min(6,tick+1+h);
                    if(t==due) {
                        for(int s=0;s<N;s++) {
                            int x=s==32?16:(s==31?-16:s-15);
                            for(int a=0;a<3;a++) if(x>8*(a-1)) f[s]=f[s]+w[col][76+3*h+a];
                        }
                    }
                }
            }
            if(!t) break;
            for(int s=0;s<N;s++) {
                int label=(s==32 || (s>15 && s<31));
                f[s]=product(f[s],emit[t-1][label]);
            }
            expect(tables[schedule[t-1]],f,z);
            std::swap(f,z);
        }
        I y=product(f[15-prior]+f[15+prior],I{S/2,S/2});
        if(col==H) {
            denominator=y;
            if(y.lo<S/65536) return 0;
        } else {
            // Intersect the conditional quotient with a bound on the centered reward.
            Z limit=0;
            for(int k=43;k<85;k++) limit+=std::max(std::abs(w[col][k].lo),std::abs(w[col][k].hi));
            limit+=std::abs(center[col]);
            assert(limit<256*S);
            I t=ratio(y,denominator,limit);
            t=t+I{center[col],center[col]}+b[col];
            for(int k=0;k<43;k++) t=t+product(w[col][k],pub[k]);
            result[col]={tanh_bound(t.lo,false),tanh_bound(t.hi,true)};
        }
    }
    I outputs[4];
    for(int k=0;k<4;k++) {
        outputs[k]=c[k];
        for(int j=0;j<H;j++) outputs[k]=outputs[k]+product(v[k][j],result[j]);
    }
    scores[0]={0,0};
    for(int k=1;k<=3;k++) scores[k]=outputs[k-1];
    I a=product(outputs[3],I{S/2,S/2});
    I positive{tanh_bound(a.lo,false),tanh_bound(a.hi,true)};
    scores[4]=-positive;
    scores[5]=positive;
    return 1;
}
