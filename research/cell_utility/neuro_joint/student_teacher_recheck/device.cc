// Ordered, shadow-only replay over complete reports. Never execute a real tool.
#include "../student_teacher_watch/monitor.cc"

namespace {
constexpr int VERIFY=3;
constexpr int MARK=32767;  // genuine score magnitude <=3*535, or <=570 in the monitor
}

extern "C" int confirm(const u8* packet,int size,int k,const u8* cfg,int length,
                        const u16* ranks,const u8* tags,const u8* ready,
                        int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !cfg || length!=7 || !ranks || !tags || !ready ||
       !needs || !actions || periods<1 || nodes<1 || nodes>48 || k>535) return 1;
    const int cap=cfg[0]+256*cfg[1];
    const int cutoff=cfg[2]+256*cfg[3]-2*k;
    const int maximum=cfg[4];
    const bool extra=cfg[5]!=0;
    if(cfg[6]>1 || cfg[5]>1 || maximum<1 || maximum+int(extra)>M ||
       cutoff>2*k || cap<1 || cap>571 || (cfg[6] && cap>8)) return 2;
    const Mode mode{u16(cap),N,u8(cfg[6]?HARD:MONITOR)};
    for(int i=0;i<periods;i++) for(int a=0;a<nodes;a++){
        State s{};
        start(&s,u64(i),packet,k);
        for(int j=0;j<N;j++){
            const auto n=(std::size_t(i)*N+j)*nodes+a;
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
                if(key<0 || key>=KEYS) return 3;
                s.action=u8(jump(packet,key)>=cutoff?USE:LOCAL);
                s.score=0;
            } else if(s.action==USE && extra){
                s.action=ASK;
                s.score=MARK;
            } else if(s.action==ASK && j+1>=maximum){
                s.action=LOCAL;
            }
        }
    }
    return 0;
}
