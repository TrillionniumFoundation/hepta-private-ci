// Shadow control only. The caller supplies a shared period number and the completion barrier.
#include <cstdint>
#include <cstddef>

namespace {
using u8=std::uint8_t;
using u16=std::uint16_t;
using u64=std::uint64_t;
constexpr int N=64,M=16,KEYS=20825,LOCAL=0,ASK=1,USE=2;
constexpr int square(int n){return n*(n+1)/2;}
constexpr int cube(int n){return n*(n+1)*(n+2)/6;}

template<int (*binom)(int)>
static int invert(int n,int cap) {
    int a=0,b=cap+1;
    while(b-a>1){
        const int mid=(a+b)/2;
        if(binom(mid)<=n) a=mid;
        else b=mid;
    }
    return a;
}

static int total(int rank,int own) {
    if(rank<0 || rank>=19600 || own<0 || own>3) return -1;
    const int c=invert<cube>(rank,47);
    const int v=rank-cube(c);
    const int b=invert<square>(v,c);
    const int a=v-square(b);
    if(a>b || b>c || c>47) return -1;
    return a+(own<1)+square(b+(own<2))+cube(c+(own<3));
}

static int jump(const u8* packet,int index) {
    const int r=packet[2*index]+256*packet[2*index+1];
    return r>=32768?r-65536:r;
}

static int decision(const u8* packet,int k,int t,int x) {
    if(x < -k) return LOCAL;
    if(x>k) return USE;
    return packet[2*KEYS+t*(2*k+1)+x+k];
}

struct State {
    u64 epoch;
    std::int16_t score;
    u16 radius;
    u8 position;
    u8 action;
    u8 pending;
    u8 ok;
};
static_assert(sizeof(State)==16);

static int cancel(State* s) {
    if(s){s->ok=0; s->action=LOCAL; s->pending=0;}
    return LOCAL;
}
}

extern "C" int validate(const u8* packet,int size,int k) {
    if(!packet || k<1 || k>10000 || size!=2*KEYS+(M+1)*(2*k+1)) return 1;
    for(int j=0;j<KEYS;j++){
        const int v=jump(packet,j);
        if(v < -2*k || v>2*k) return 2;
    }
    for(int t=0;t<=M;t++){
        if(decision(packet,k,t,-k)!=LOCAL || decision(packet,k,t,k)!=USE) return 3;
        for(int x=-k;x<=k;x++){
            const int action=decision(packet,k,t,x);
            if(action>USE || (t==M && action==ASK)) return 4;
        }
    }
    return 0;
}

// A validated immutable packet is pinned for all calls until the next synchronized reset.
extern "C" void start(State* s,u64 epoch,const u8* packet,int k) {
    *s=State{epoch,0,u16(k),0,u8(decision(packet,k,0,0)),0,1};
}

extern "C" int request(State* s,u64 epoch,int slot) {
    if(!s || !s->ok || s->pending || epoch!=s->epoch || slot!=s->position ||
       slot<0 || slot>=N) return cancel(s);
    s->pending=1;
    return s->action;
}

extern "C" int receive(State* s,u64 epoch,int slot,const u8* packet,int rank,int tag,int complete) {
    if(!s || !s->ok || !s->pending || !packet || epoch!=s->epoch || slot!=s->position ||
       slot<0 || slot>=N) return cancel(s);
    s->pending=0;
    s->position++;
    if(s->action==LOCAL) return LOCAL;
    if(complete!=1) return cancel(s);
    const int key=total(rank,tag);
    if(key<0 || key>=KEYS) return cancel(s);
    if(s->action==USE) return USE;
    if(s->action!=ASK || slot>=M) return cancel(s);
    // At most 3K in magnitude. The unchecked sum is formed in int, K<=10000.
    const int x=int(s->score)+jump(packet,key);
    s->score=std::int16_t(x);
    s->action=u8(decision(packet,s->radius,slot+1,x));
    return LOCAL;
}

extern "C" int run(const u8* packet,int size,int k,const u16* ranks,const u8* tags,
                   const u8* complete,int periods,int nodes,u8* demands,u8* actions) {
    if(validate(packet,size,k) || !ranks || !tags || !complete || !demands || !actions ||
       periods<1 || nodes<1 || nodes>48) return 1;
    for(int h=0;h<periods;h++) for(int z=0;z<nodes;z++){
        State s;
        start(&s,u64(h),packet,k);
        for(int j=0;j<N;j++){
            const auto n=(std::size_t(h)*N+j)*nodes+z;
            const int need=request(&s,u64(h),j);
            demands[n]=u8(need);
            const int use=(need==LOCAL)
                ? receive(&s,h,j,packet,0,0,0)
                : receive(&s,h,j,packet,ranks[n],tags[n],complete[n]);
            actions[n]=u8(use);
        }
    }
    return 0;
}
