// Independent calendar planner, sharing only the interval algebra and input packets.
#include "../gate/cover.cpp"
namespace {
struct Values {
    // State is the set of sides used. 0 none, 1 call, 2 put, 3 both.
    // Each entry is an upper bound per latency, maximised separately.
    I m[4][6];
    int ok;
    void reset(bool empty){
        ok=empty;
        if(empty)for(auto& r:m[0])r=0;
    }
    void offer(int status,const I* v) {
        if(ok&(1<<status))for(int a=0;a<6;a++)m[status][a]=std::max(m[status][a],v[a]);
        else {ok|=1<<status;for(int a=0;a<6;a++)m[status][a]=v[a];}
    }
    void fold(int action,const Slot& k,const Values& next){
        if(action&& !k.complete)return;
        for(int b=next.ok;b;b&=b-1){
            int s=__builtin_ctz((unsigned)b);
            I r[6];
            for(int j=0;j<3;j++){
                I gain=action?k.r[j][action-1]:0;
                r[j]=next.m[s][j]+gain;
                I v=next.m[s][3+j]*15;
                I u=(v+(v>0?15:0))/16;
                r[3+j]=std::max(-4*den,std::min(4*den,gain+u));
            }
            offer(action|s,r);
        }
    }
    void combine(const Values& x,const Values& y){
        reset(false);
        for(int s=0;s<4;s++)if(x.ok&(1<<s))
            for(int t=0;t<4;t++)if(y.ok&(1<<t)){
                I r[6];
                for(int j=0;j<6;j++)r[j]=x.m[s][j]+y.m[t][j];
                offer(s|t,r);
            }
    }
};
struct Joint:Cover {
    int window,require_likelihood;
    Z sample[6];
    int filter(Box q) const {
        auto x=hull(q.x,q.a),y=hull(q.y,q.b),z=hull(q.z,q.c);
        Z n=std::max(4*(K+y.lo),4*K+2*y.lo+mag(x).lo);
        if((mode==1&&4*z.hi<n)||(mode==2&&I(z.lo)*n>I(4*K)*K))return 1;
        // If alpha*(y+3)<=1/6, even the best central allocation violates NLL<=2.25.
        if(require_likelihood){
            if(mode==1&&z.lo>=6*(y.hi+3*K))return 1;
            if(mode==2&&I(6)*z.hi*(y.hi+3*K)<=I(K)*K)return 1;
        }
        Law v{};
        if(mode==2)refit(q,v);
        for(int phase=0;phase<2;phase++) {
            Values sums[2]{},*agg=sums;
            agg->reset(true);
            for(int start=phase*120;start<(phase+1)*120;start+=window){
                Values terminal{};
                terminal.reset(true);
                Values *end=&terminal;
                Values work[2][3]{};
                for(int i=start+window-1;i>=start;i--) {
                    const Slot& k=slots[i];
                    Values *next=work[i%2],*prev=work[1-i%2];
                    auto h=add(x,k.h);
                    for(int b=0;b<3;b++){
                        auto from=[&](int n)->const Values&{return i%4==3?*end:prev[n];};
                        next[b].reset(false);
                        if(!k.visible||!b){
                            next[b].fold(0,k,from(b));
                            continue;
                        }
                        J f{};
                        if(mode==2){
                            auto w=v.v[i%4];
                            f=sub(w[b],base(q,k,w[b-1]));
                            f.lo=std::max(0LL,f.lo);
                        }else f=add(times(k.c[b],add(y,k.l)),times(k.w[b],z));
                        if(h.hi>=-f.hi&&h.lo<=f.hi)next[b].fold(0,k,from(b));
                        if(h.hi>=f.lo)next[b].fold(1,k,from(b-1));
                        if(h.lo<=-f.lo)next[b].fold(2,k,from(b-1));
                    }
                    if(i%4==0){
                        end=next+2;
                        if(!end->ok)return 2;
                    }
                }
                Values *dst=(agg==sums?sums+1:sums);
                dst->combine(*agg,*end);
                agg=dst;
            }
            if(!(agg->ok&8))return 3;
            for(int j=0;j<3;j++)if(agg->m[3][j]<=0)return 4;
            for(int j=3;j<6;j++)if(agg->m[3][j]<=0)return 5;
        }
        return 0;
    }
    void visit(Box q,int depth){
        if(counts[6]||counts[0]>400000){counts[6]=1;return;}
        counts[0]++;
        int k=filter(q);
        if(k){counts[k]++;return;}
        if(depth>=56){
            counts[6]=1;
            sample[0]=q.x;sample[1]=q.y;sample[2]=q.z;
            sample[3]=q.a;sample[4]=q.b;sample[5]=q.c;
            return;
        }
        Z w=q.c*(mode==2?750:11);
        if(q.a*1000>=330*q.b&&q.a*1000>=w){
            assert(q.a>=2&&q.a%2==0);q.a/=2;
            q.x-=q.a;visit(q,depth+1);q.x+=2*q.a;visit(q,depth+1);
        }else if(330*q.b>=w){
            assert(q.b>=2&&q.b%2==0);q.b/=2;
            q.y-=q.b;visit(q,depth+1);q.y+=2*q.b;visit(q,depth+1);
        }else{
            assert(q.c>=2&&q.c%2==0);q.c/=2;
            q.z-=q.c;visit(q,depth+1);q.z+=2*q.c;visit(q,depth+1);
        }
    }
};
}
extern "C" void joint(const Z* d,Z* counts,int mode,const Z* fit,Z rad,int window,Z* sample,const Z* bands,int require_likelihood){
    assert(mode>=0&&mode<3&&(window==40||window==4));
    Joint solver{};
    solver.counts=counts;
    solver.mode=mode;
    solver.window=window;solver.require_likelihood=require_likelihood;
    solver.radius=rad;
    solver.build(d,fit);
    auto expand=[&](Slot& s){
        if(!s.visible)return;
        assert(bands[0]>=0&&bands[1]>=0&&bands[0]<K&&bands[1]<K);
        s.h=add(s.h,hull(0,bands[0]));
        s.l=add(s.l,hull(0,bands[1]));
        s.l.lo=std::max(0LL,s.l.lo);s.l.hi=std::min(K,s.l.hi);
    };
    for(int j=0;j<79;j++){
        solver.fit[j].visible=true;
        expand(solver.fit[j]);bands+=2;
    }
    for(int j=0;j<240;j++){expand(solver.slots[j]);bands+=2;}
    Z z=mode==2?K/2:mode==1?1024*K:0;
    solver.visit({0,32*K,z,4*K,32*K,z},0);
    for(int i=0;i<6;i++)sample[i]=solver.sample[i];
}
