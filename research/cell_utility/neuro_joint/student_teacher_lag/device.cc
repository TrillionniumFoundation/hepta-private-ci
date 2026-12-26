// A six-bit FIFO delays actual use after the shadow decision. No command crosses a period.
#include "../student_teacher_ambiguous/device.cc"

extern "C" int delayed(const u8* packet,int size,int k,const u8* cfg,int length,
                       const u16* ranks,const u8* tags,const u8* ready,
                       int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !cfg || length<4 || !ranks || !tags || !ready ||
       !needs || !actions || periods<1 || nodes<1 || nodes>48 || k>535) return 1;
    const int bound=cfg[0]+256*cfg[1];
    const int maximum=cfg[2];
    if(maximum<1 || maximum>M || length!=4+maximum*7 || bound<1 || bound>548 ||
       decision(packet,k,0,0)!=ASK) return 2;
    const int lag=cfg[length-1];
    if(lag>6) return 3;
    for(int t=1;t<=maximum;t++){
        const Rule z=gate(cfg,t);
        if((z.kind!=WINDOW && z.kind!=ONCE) || t+1+(z.kind==WINDOW)+lag>M ||
           z.h< -2*k || z.h>2*k || (z.kind==WINDOW && (z.low< -2*k || z.high>2*k ||
           z.low>=z.high || z.low>z.h || z.h>z.high))) return 4;
    }
    const Mode mode{u16(bound),N,MONITOR};
    for(int i=0;i<periods;i++) for(int z=0;z<nodes;z++){
        State s{};
        u8 pending=0;
        start(&s,u64(i),packet,k);
        for(int j=0;j<N;j++){
            const auto n=(std::size_t(i)*N+j)*nodes+z;
            const int signal=request(&s,u64(i),j);
            const bool started=signal==USE;
            const bool cooperate=lag==0?started:(pending&1u);
            const bool wait=!cooperate && (started || pending!=0);
            if(lag) pending=u8((pending>>1)|(unsigned(started)<<(lag-1)));
            const int mark=s.score;
            const bool first=signal==ASK && mark==FIRST;
            const bool second=signal==ASK && mark>=SECOND-2*k && mark<=SECOND+2*k;
            if(signal==ASK && (cooperate || wait)) return 5;
            needs[n]=u8(first?3:second?4:cooperate?USE:wait?5:signal);
            actions[n]=LOCAL;
            if(needs[n] && (ready[n]!=1 || ranks[n]>=19600 || tags[n]>=4)){
                pending=0;
                cancel(&s);
                continue;
            }
            if(cooperate) actions[n]=USE;
            if(signal==LOCAL){
                receive(&s,i,j,packet,0,0,0);
                continue;
            }
            if(first || second) s.score=0;
            const int value=receive(&s,i,j,packet,ranks[n],tags[n],ready[n]);
            update(&s,signal,value,ranks[n],tags[n],packet,mode);
            if(!s.ok){pending=0; actions[n]=LOCAL; continue;}
            if(signal!=ASK) continue;
            if(first || second) {
                const int key=total(ranks[n],tags[n]);
                const int t=j-int(second);
                if(t<1 || t>maximum || key<0 || key>=KEYS) return 6;
                const Rule h=gate(cfg,t);
                const int x=jump(packet,key);
                s.score=0;
                if(second) s.action=u8(mark-SECOND+x>=h.h?USE:LOCAL);
                else if(h.kind==ONCE) s.action=u8(x>=h.h?USE:LOCAL);
                else if(x>=h.low && x<h.high){
                    s.score=std::int16_t(SECOND+x);
                    s.action=ASK;
                } else s.action=u8(x>=h.high?USE:LOCAL);
            } else if(s.action==USE){
                if(j>=maximum) return 7;
                s.action=ASK;
                s.score=FIRST;
            } else if(s.action==ASK && j+1>=maximum){
                s.action=LOCAL;
            }
        }
    }
    return 0;
}
