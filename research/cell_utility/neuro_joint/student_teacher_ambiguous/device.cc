// Every trial or validation board uses the local action. Only later boards may cooperate.
#include "../student_teacher_watch/monitor.cc"

namespace {
constexpr int NO=0,NOW=1,ONCE=2,TWICE=3,WINDOW=4,WAIT=5;
constexpr int FIRST=30000,SECOND=25000;
int read_signed(const u8* bytes) {
    int x=bytes[0]+256*bytes[1];
    return x>=32768?x-65536:x;
}
struct Rule {int kind,h,low,high;};
Rule gate(const u8* cfg,int tick) {
    const u8* b=cfg+3+(tick-1)*7;
    return {b[0],read_signed(b+1),read_signed(b+3),read_signed(b+5)};
}
}

extern "C" int two_steps(const u8* packet,int size,int k,const u8* cfg,int length,
                          const u16* ranks,const u8* tags,const u8* ready,
                          int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !cfg || length<3 || !ranks || !tags || !ready ||
       !needs || !actions || periods<1 || nodes<1 || nodes>48 || k>535) return 1;
    const int bound=cfg[0]+256*cfg[1];
    const int maximum=cfg[2];
    if(maximum<1 || maximum>M || length!=3+maximum*7 || bound<1 || bound>571 ||
       decision(packet,k,0,0)!=ASK) return 2;
    for(int t=1;t<=maximum;t++){
        const Rule z=gate(cfg,t);
        if(z.kind>WAIT || t+(z.kind>=ONCE)+(z.kind>=TWICE)>M ||
           z.h< -4*k || z.h>4*k || (z.kind==ONCE && (z.h< -2*k || z.h>2*k)) ||
           (z.kind>=WINDOW && (z.low< -2*k || z.high>2*k || z.low>=z.high ||
                               z.low>z.h || z.h>z.high))) return 3;
    }
    const Mode mode{u16(bound),N,MONITOR};
    for(int i=0;i<periods;i++) for(int z=0;z<nodes;z++){
        State s{};
        start(&s,u64(i),packet,k);
        for(int j=0;j<N;j++){
            const auto n=(std::size_t(i)*N+j)*nodes+z;
            const int action=request(&s,u64(i),j);
            const int mark=s.score;
            const bool first=action==ASK && mark==FIRST;
            const bool second=action==ASK && mark>=SECOND-2*k && mark<=SECOND+2*k;
            needs[n]=u8(first?3:second?4:action);
            if(action==LOCAL) {
                actions[n]=u8(receive(&s,i,j,packet,0,0,0));
                continue;
            }
            if(first || second) s.score=0;
            const int value=receive(&s,i,j,packet,ranks[n],tags[n],ready[n]);
            actions[n]=u8(update(&s,action,value,ranks[n],tags[n],packet,mode));
            if(!s.ok || action!=ASK) continue;
            if(first || second) {
                const int key=total(ranks[n],tags[n]);
                const int t=j-int(second);
                if(t<1 || t>maximum || key<0 || key>=KEYS) return 4;
                const Rule h=gate(cfg,t);
                const int x=jump(packet,key);
                s.score=0;
                if(second){
                    const int prior=mark-SECOND;
                    s.action=u8(prior+(h.kind==WAIT?0:x)>=h.h?USE:LOCAL);
                } else if(h.kind==ONCE){
                    s.action=u8(x>=h.h?USE:LOCAL);
                } else if(h.kind==TWICE || (x>=h.low && x<h.high)){
                    s.score=std::int16_t(SECOND+x);
                    s.action=ASK;
                } else s.action=u8(x>=h.high?USE:LOCAL);
            } else if(s.action==USE) {
                if(j>=maximum) return 5;
                const Rule h=gate(cfg,j+1);
                if(h.kind==NO) s.action=LOCAL;
                else if(h.kind!=NOW){
                    s.action=ASK;
                    s.score=FIRST;
                }
            } else if(s.action==ASK && j+1>=maximum){
                s.action=LOCAL;
            }
        }
    }
    return 0;
}
