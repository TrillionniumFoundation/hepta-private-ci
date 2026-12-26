// Per-device shadow evaluation. A shared mode is fixed before the next report arrives.
#include "../student_teacher_watch/monitor.cc"

namespace {
constexpr int VERIFY=3,MARK=32767;
int gate(const u8* cfg,int time) {
    const u8* q=cfg+3+(time-1)*2;
    const int x=q[0]+256*q[1];
    return x>=32768 ? x-65536 : x;
}
}

extern "C" int schedule(const u8* packet,int size,int k,const u8* cfg,int length,
                         const u16* ranks,const u8* tags,const u8* ready,
                         int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !cfg || length<3 || !ranks || !tags || !ready ||
       !needs || !actions || periods<1 || nodes<1 || nodes>48 || k>535) return 1;
    const int cap=cfg[0]+256*cfg[1];
    const int maximum=cfg[2];
    const bool hard=cap>32767;
    const int bound=cap&32767;
    if(maximum<1 || maximum>M || length!=3+maximum*2 || bound<1 || bound>571 ||
       (hard && bound>8) || decision(packet,k,0,0)!=ASK) return 2;
    const int deny=2*k+1;
    for(int t=1;t<=maximum;t++){
        const int h=gate(cfg,t);
        if(h>deny || h< -deny || (t==M && h!=deny && h!= -deny)) return 3;
    }
    const Mode mode{u16(bound),N,u8(hard?HARD:MONITOR)};
    for(int i=0;i<periods;i++) for(int z=0;z<nodes;z++){
        State s{};
        start(&s,u64(i),packet,k);
        for(int j=0;j<N;j++){
            const auto n=(std::size_t(i)*N+j)*nodes+z;
            const int action=request(&s,u64(i),j);
            const bool verify=action==ASK && s.score==MARK;
            needs[n]=u8(verify?VERIFY:action);
            if(action==LOCAL) {
                actions[n]=u8(receive(&s,i,j,packet,0,0,0));
                continue;
            }
            if(verify) s.score=0;
            const int value=receive(&s,i,j,packet,ranks[n],tags[n],ready[n]);
            actions[n]=u8(update(&s,action,value,ranks[n],tags[n],packet,mode));
            if(!s.ok || action!=ASK) continue;
            if(verify){
                const int key=total(ranks[n],tags[n]);
                if(j<1 || j>maximum || key<0 || key>=KEYS) return 4;
                s.action=u8(jump(packet,key)>=gate(cfg,j)?USE:LOCAL);
                s.score=0;
            } else if(s.action==USE) {
                if(j>=maximum) return 5;
                const int h=gate(cfg,j+1);
                if(h==deny) s.action=LOCAL;
                else if(h!= -deny){
                    s.action=ASK;
                    s.score=MARK;
                }
            } else if(s.action==ASK && j+1>=maximum){
                s.action=LOCAL;
            }
        }
    }
    return 0;
}
