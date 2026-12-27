// Quantised outer bounds for the continuum of nonnegative affine calibrations.
// Every physical real is scaled by K, each input converted by floor in cover.py.
// Command-line research artifact only. Compile with assertions enabled.
#include <cassert>
#include <cstdint>
#include <algorithm>
#include <cstdlib>
namespace {
using I=__int128;
using Z=long long;
constexpr int N=240;
constexpr Z K=Z(1)<<30;
constexpr I dead=-(I(1)<<110);
constexpr I den=I(1)<<58;
struct Box { Z x,y,z,a,b,c; };   // centres, radii
struct J { Z lo,hi; };
struct Slot {
    J h,l,c[3],w[3];
    bool visible,complete;
    I r[3][2];
};
struct DP {
    I m[3]; unsigned sides;
    void reset(I v){for(auto &p:m)p=v;sides=0;}
    void join(const DP& v,const Slot& r,int s) {
        if(v.m[0]==dead|| (s!=0&&!r.complete))return;
        for(int j=0;j<3;++j)m[j]=std::max(m[j],v.m[j]+(s?r.r[j][s-1]:0));
        sides|=v.sides|(s==1?1:s==2?2:0);
    }
};
Z down(I n,I d=K){assert(d>0);return Z(n/d-(n%d<0));}
Z up(I n,I d=K){return -down(-n,d);}
J add(J u,J v){return {u.lo+v.lo,u.hi+v.hi};}
J sub(J u,J v){return {u.lo-v.hi,u.hi-v.lo};}
J times(J u,J v){
    I a=I(u.lo)*v.lo,b=I(u.lo)*v.hi,c=I(u.hi)*v.lo,d=I(u.hi)*v.hi;
    return {down(std::min({a,b,c,d})),up(std::max({a,b,c,d}))};
}
J mag(J u){return {std::max({-u.hi,u.lo,0LL}),std::max(-u.lo,u.hi)};}
J join(J u,J v){return {std::max(u.lo,v.lo),std::max(u.hi,v.hi)};}
J hull(Z u,Z r){return {u-r,u+r};}
J input(Z u,Z r=0){return {u-r,u+r+1};}
struct Cover {
    Slot slots[N],fit[79];
    int mode;
    Z *counts;
    struct Law {J v[4][3];};
    Z radius;
    J base(Box q,const Slot &k,J lower) const {
        // Value excl. direction. Costs < 1, discount continuation nonnegative.
        J a=hull(q.z,q.c);
        J v=sub(times(a,lower),k.c[1]);
        J p=add(hull(q.y,q.b),k.l);
        Z e=std::max(0LL,lower.hi-down(I(2*K+k.c[1].lo)*K,a.hi));
        return add(times(v,p),{-e,e});
    }
    void refit(Box q,Law& s) const {
        for(int t=2;t>=0;t--){
            for(int b=1;b<=2;b++){
                J total{};
                for(auto& k:fit){
                    J m=mag(add(hull(q.x,q.a),k.h));
                    J f=add(base(q,k,s.v[t+1][b-1]),m);
                    total=add(total,join(s.v[t+1][b],f));
                }
                s.v[t][b]={down(I(15)*total.lo,16*79),up(I(15)*total.hi,16*79)};
                assert(s.v[t][b].lo>=0&&s.v[t][b].hi<10000*K);
            }
        }
    }
    void fill(Slot& s,const Z *p){
        s.h=input(p[0],8*radius);
        s.l=input(p[1],radius);
        s.l.lo=std::max(s.l.lo,0LL);
        s.l.hi=std::min(s.l.hi,K);
        s.c[1]=input(p[2]);
        assert(s.c[1].lo>K/6&&s.c[1].hi<K&&s.l.lo<=s.l.hi);
    }
    void build(const Z *data,const Z *train) {
        for(auto& k:fit){fill(k,train);train+=3;}
        for(auto& t:slots){
            t.visible=data[0]!=0;
            if(t.visible){
                fill(t,data+1);
                t.w[1]=input(data[4]);t.c[2]=input(data[5]);t.w[2]=input(data[6]);
                for(int b=1;b<=2;b++) {
                    if(t.w[b].lo==0)t.w[b]={0,0};
                    assert(t.c[b].lo>K/6&&t.c[b].hi<K);
                    assert(t.w[b].lo==0||t.w[b].lo>K/250);
                }
            }
            t.complete=true;
            for(int j=0;j<3;j++){
                Z a=data[7+2*j],b=data[8+2*j];
                if(a==INT64_MIN||b==INT64_MIN){t.complete=false;continue;}
                t.r[j][0]=I(a)-I(b)-den/2;
                t.r[j][1]=-I(a)-I(b)-den/2;
            }
            data+=13;
        }
    }
    // 1 no common parameter, 2 forced missing, 3 no dual action, 4 cash, 5 delete-one cash
    int check(Box q) const {
        auto x=hull(q.x,q.a),y=hull(q.y,q.b),z=hull(q.z,q.c);
        Z n=std::max(4*(K+y.lo),4*K+2*y.lo+mag(x).lo);
        if((mode==1&&4*z.hi<n)||(mode==2&&I(z.lo)*n>I(4*K)*K))return 1;
        Law v{};
        if(mode==2)refit(q,v);
        for(int phase=0;phase<2;phase++) {
            int signs=0;
            I cash[3]={},best[3]={};
            for(int d=0;d<3;d++) {
                I part[3]={};
                for(int i=phase*120+d*40;i<phase*120+(d+1)*40;i+=4) {
                    DP state[2][3];
                    for(auto& w:state[0])w.reset(0);
                    for(int t=0;t<4;t++){
                        const Slot& k=slots[i+3-t];
                        DP *prev=state[t%2],*next=state[(t+1)%2];
                        next[0].reset(0);
                        for(int b=1;b<=2;b++){
                            if(!k.visible){next[b]=prev[b];continue;}
                            auto h=add(x,k.h);
                            J f{};
                            if(mode==2){
                                auto w=v.v[3-t];
                                f=sub(w[b],base(q,k,w[b-1]));
                                f.lo=std::max(0LL,f.lo);
                            }else{
                                f=add(times(k.c[b],add(y,k.l)),times(k.w[b],z));
                            }
                            next[b].reset(dead);
                            if(h.hi>=-f.hi&&h.lo<=f.hi)next[b].join(prev[b],k,0);
                            if(h.hi>=f.lo)next[b].join(prev[b-1],k,1);
                            if(h.lo<=-f.lo)next[b].join(prev[b-1],k,2);
                        }
                    }
                    auto out=state[0][2];
                    if(out.m[0]==dead)return 2;
                    signs|=out.sides;
                    for(int j=0;j<3;j++)part[j]+=out.m[j];
                }
                for(int j=0;j<3;j++){cash[j]+=part[j];best[j]=std::max(best[j],part[j]);}
            }
            if(signs!=3)return 3;
            for(int j=0;j<3;j++) {
                if(cash[j]<=0)return 4;
                if(cash[j]<=best[j])return 5;
            }
        }
        return 0;
    }
    void walk(Box q,int d){
        if(counts[6]||counts[0]>500000){counts[6]=1;return;}
        counts[0]++;
        int k=check(q);
        if(k){counts[k]++;return;}
        if(d>=56){counts[6]=1;return;}
        Z w=q.c*(mode==2?750:11);
        if(q.a*1000>=330*q.b&&q.a*1000>=w){
            assert(q.a>=2&&q.a%2==0);
            q.a/=2;q.x-=q.a;walk(q,d+1);q.x+=2*q.a;walk(q,d+1);
        }else if(330*q.b>=w){
            assert(q.b>=2&&q.b%2==0);
            q.b/=2;q.y-=q.b;walk(q,d+1);q.y+=2*q.b;walk(q,d+1);
        }else{
            assert(q.c>=2&&q.c%2==0);
            q.c/=2;q.z-=q.c;walk(q,d+1);q.z+=2*q.c;walk(q,d+1);
        }
    }
};
}
extern "C" void prove(const Z* d,Z* counts,int mode,const Z* fit,Z rad){
    Cover solver{};
    solver.counts=counts;
    solver.mode=mode;
    solver.radius=rad;
    solver.build(d,fit);
    Z z=mode==2?K/2:mode==1?1024*K:0;
    solver.walk({0,32*K,z,4*K,32*K,z},0);
}
