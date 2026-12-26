// Dyadic box exclusion over continuous (positive-channel gain, negative-channel gain).
// Compile with -ffp-contract=off -fno-fast-math and IEEE binary64.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>
#include <cfenv>

namespace {
using I=__int128;
constexpr int N=240, M=348, DEG=7;
constexpr I DEN=I(20)<<57, U=DEN*4096, NONE=-(I(1)<<110);
constexpr int K=1024, SHIFT=256*K;
struct Box {double x,y,r;};
struct Interval {double lo,hi;};
struct Problem {
    const double *e;
    const double (*z)[7],(*h)[7][2],(*coef)[2][3][7];
    const int *idx,*winner,*scope;
    I reward[N][3][2];
    // For |x| <= 240 the lookup and Taylor polynomial have relative error <1e-10.
    double ex(double x){
        assert(std::abs(x)<=240);
        int n=int(std::floor(x*K));
        double t=x-n/double(K);
        return e[n+SHIFT]*(1+t*(1+t*(0.5+t*(1./6))));
    }
    Interval logit(int i,int a,Box q){
        double t=z[i][a]+h[i][a][0]*q.x+h[i][a][1]*q.y;
        double r=(std::abs(h[i][a][0])+std::abs(h[i][a][1]))*q.r+1e-10;
        return {t-r,t+r};
    }
    // Compute a superset of comparisons whose winning sign can occur on the box.
    // Strictly positive = first action wins, negative = second, 0 admits either.
    int margin(const double *c,const Interval *ee) {
        double pl=0,ph=0,nl=0,nh=0;
        for(int j=0;j<7;j++) {
            if(c[j]>0){pl+=c[j]*ee[j].lo;ph+=c[j]*ee[j].hi;}
            else {nl-=c[j]*ee[j].lo;nh-=c[j]*ee[j].hi;}
        }
        if(pl>(1.+1e-8)*nh) return 1;
        if(nl>(1.+1e-8)*ph) return -1;
        return 0;
    }
    // Each bit denotes WAIT, CALL, PUT respectively.
    void options(int s,Box q,int *mask) {
        int i=idx[s];
        mask[0]=1;
        if(i<0){mask[1]=mask[2]=1;return;}
        Interval ee[7];
        for(int j=0;j<7;j++) {
            auto l=logit(i,j,q);
            ee[j]={ex(l.lo),ex(l.hi)};
        }
        for(int b=1;b<3;b++) {
            auto c=coef[s][b-1];
            int cw=margin(c[0],ee),pw=margin(c[1],ee),cp=margin(c[2],ee);
            mask[b]=(cw<=0&&pw<=0?1:0)|(cw>=0&&cp>=0?2:0)|(pw>=0&&cp<=0?4:0);
            assert(mask[b]!=0);
        }
    }
    static I scaled(double x) {
        assert(std::isfinite(x)&&std::abs(x)<20);
        double t=std::ldexp(x,57);
        assert(t==std::trunc(t));
        return I(t)*20;
    }
    void setup(const double (*pay)[3][2],bool single_lag) {
        for(int s=0;s<N;s++) {
            bool missing=false;
            for(int l=0;l<3;l++)
                if(!std::isfinite(pay[s][l][0])||!std::isfinite(pay[s][l][1]))missing=true;
            for(int l=0;l<3;l++)
                for(int a=0;a<2;a++)
                    reward[s][l][a]=((missing&&!single_lag)||!std::isfinite(pay[s][l][0])||!std::isfinite(pay[s][l][1]))?NONE:(a?-1:1)*scaled(pay[s][l][0])-scaled(pay[s][l][1]);
        }
    }
    struct Value {I cash,ndu;};
    // Best cash and NDU independently, relaxing correlations even between neighbouring slots.
    Value hour(int hour,int lag,I fee,const int (*m)[3]) {
        Value dp[2][3]{};
        for(int t=3;t>=0;t--) {
            int s=4*hour+t;
            for(int b=0;b<=2;b++) {
                Value val={NONE,NONE};
                for(int a=0;a<3;a++) if(m[s][b]&(1<<a)) {
                    I r=a?reward[s][lag][a-1]:0;
                    if(r==NONE) continue;
                    if(a) r-=fee;
                    Value nxt=dp[(t+1)&1][b-(a!=0)];
                    if(nxt.cash==NONE) continue;
                    assert((nxt.ndu*15)%16==0);
                    val.cash=std::max(val.cash,r+nxt.cash);
                    val.ndu=std::max(val.ndu,std::clamp(r*4096+nxt.ndu*15/16,-4*U,4*U));
                }
                dp[t&1][b]=val;
            }
        }
        return dp[0][2];
    }
    bool possible(int part,int lag,I fee,int deletion,const int (*m)[3]) {
        Value days[3]{},total{};
        for(int j=0;j<30;j++) {
            Value v=hour(30*part+j,lag,fee,m);
            if(v.cash==NONE)return false;
            days[j/10].cash+=v.cash;
            days[j/10].ndu+=v.ndu;
            total.cash+=v.cash;
            total.ndu+=v.ndu;
        }
        if(total.cash<=0||(deletion!=3&&total.ndu<=0))return false;
        if(deletion)for(auto day:days)
            if(total.cash<=day.cash||(deletion==1&&total.ndu<=day.ndu))return false;
        return true;
    }
    int exclude(Box q,int del,int max_lost,int max_late,int max_changes){
        if(max_lost<M||max_late<M||max_changes<M) {
            int lost=0,late=0,flips=0;
            for(int i=0;i<M;i++){
                if(!scope[i]&&max_changes>=M)continue;
                auto v=logit(i,winner[i],q);
                for(int j=0;j<7;j++)if(j!=winner[i]&&logit(i,j,q).lo>v.hi) {
                    flips++;lost+=scope[i]>0;late+=scope[i]==2;
                    break;
                }
                if(lost>max_lost||late>max_late||flips>max_changes)return 1;
            }
        }
        int tab[N][3];
        for(int s=0;s<N;s++)options(s,q,tab[s]);
        if(del!=6)for(int p=0;p<2;p++)for(int l=0;l<3;l++)
            if(!possible(p,l,DEN/2,false,tab))return 2+3*p+l;
        // del=1: C survives deletion under at least one of twelve cases.
        // del=2: F counterpart. del=3: C & F survive same single case.
        if(del==4||del==5||del==6) {
            for(int p=0;p<2;p++){
                bool ok=false;
                for(int l=0;l<3;l++) if(possible(p,l,0,del-3,tab))ok=true;
                if(!ok)return 8;
            }
        } else if(del) {
            for(int l=0;l<3;l++){
                if((del&1)&&!possible(0,l,0,true,tab))continue;
                if((del&2)&&!possible(1,l,0,true,tab))continue;
                return 0;
            }
            return 8;
        }
        return 0;
    }
};
} // namespace
extern "C" void check(const double* e,const double z[][7],const double h[][7][2],
  const double c[][2][3][7],const int* idx,const int* winner,const int* scope,const double pay[][3][2],
  int del,int lost,int late,int flips,int n,const double boxes[][3],int* output) {
    static_assert(std::numeric_limits<double>::is_iec559);
    assert(std::fegetround()==FE_TONEAREST);
    Problem p{e,z,h,c,idx,winner,scope,{}};
    p.setup(pay,del==6);
    for(int k=0;k<n;k++){
        Box b{boxes[k][0],boxes[k][1],boxes[k][2]};
        output[k]=p.exclude(b,del,lost,late,flips);
    }
}
