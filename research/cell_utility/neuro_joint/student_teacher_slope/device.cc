// Local shadow execution. A failed charged report cancels both attempts for this period.
#include "../student_teacher_lag/device.cc"

namespace {
constexpr int CLOSED=0,MISSED=1,STOPPED=2,EARLY=5;
static bool valid_rule(const u8* block,int size,int k){
    if(size<10 || block[2]<1 || size!=3+block[2]*7) return false;
    const int width=block[0]+block[1]*256;
    if(width<1 || width>477) return false;
    for(int n=1;n<=block[2];n++){
        const Rule g=gate(block,n);
        if(g.kind!=WINDOW || g.low< -2*k || g.high>2*k || g.low>=g.high ||
           g.h<g.low || g.h>g.high) return false;
    }
    return true;
}
}

extern "C" int recover(const u8* packet,int size,int k,const u8* spec,int length,
                        const u16* ranks,const u8* tags,const u8* valid,
                        int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !spec || length<11 || k>535 || !ranks || !tags ||
       !valid || !needs || !actions || periods<1 || nodes<1 || nodes>48) return 1;
    const int restart=spec[0];
    const int code=restart==EARLY?int(spec[length-2])+256*int(spec[length-1]):0;
    const int threshold=restart==EARLY?(code&4095)-1605:k;
    const int slope=(code>>12)-16*int(code>=32768);
    if(restart==EARLY) length-=2;
    if(threshold< -3*k || threshold>k || (restart==EARLY && spec[3]!=7)) return 2;
    const u8* first=spec+1;
    const int left=3+7*first[2];
    if((restart>STOPPED && restart!=EARLY) || 1+left>length || !valid_rule(first,left,k) ||
       first[2]>13 || decision(packet,k,0,0)!=ASK) return 2;
    const u8* second=first+left;
    if(restart==CLOSED){
        if(length!=1+left) return 3;
    } else if(!valid_rule(second,length-1-left,k) || first[2]+second[2]>10) return 4;

    for(int i=0;i<periods;i++) for(int z=0;z<nodes;z++){
        State s{};
        u64 epoch=u64(i)*2;
        start(&s,epoch,packet,k);
        const u8* cfg=first;
        bool committed=false;
        bool opened=false;
        bool permit=false;
        int origin=0;
        for(int t=0;t<N;t++){
            const auto n=(std::size_t(i)*N+t)*nodes+z;
            // This transition uses the post-32 state only. The 33rd report is still absent.
            if(t==N/2 && restart && s.ok && !s.pending && s.action==LOCAL && !committed &&
                    (restart==EARLY?permit:(!opened || restart==STOPPED))){
                cfg=second;
                origin=t;
                start(&s,++epoch,packet,k);
            }
            const int slot=t-origin;
            const int call=request(&s,epoch,slot);
            const int mark=s.score;
            const bool verify=call==ASK && mark==FIRST;
            const bool retry=call==ASK && mark>=SECOND-2*k && mark<=SECOND+2*k;
            if(committed && call==ASK) return 5;
            const bool use=committed;
            committed=call==USE;
            opened=opened || committed;
            needs[n]=u8(use?USE:committed?5:verify?3:retry?4:call);
            actions[n]=LOCAL;
            if(needs[n] && (valid[n]!=1 || ranks[n]>=19600 || tags[n]>=4)){
                committed=false;
                cancel(&s);
                continue;
            }
            if(use) actions[n]=USE;
            if(call==LOCAL){
                receive(&s,epoch,slot,packet,0,0,0);
                continue;
            }
            if(verify || retry) s.score=0;
            const auto answer=receive(&s,epoch,slot,packet,ranks[n],tags[n],valid[n]);
            const Mode mode{u16(cfg[0]+cfg[1]*256),N,MONITOR};
            update(&s,call,answer,ranks[n],tags[n],packet,mode);
            if(!s.ok){ actions[n]=LOCAL; committed=false; continue; }
            if(call!=ASK) continue;
            const int timeout=cfg[2];
            if(verify || retry){
                const int at=slot-int(retry);
                const int index=total(ranks[n],tags[n]);
                if(at<1 || at>timeout || index<0 || index>=KEYS) return 6;
                const int x=jump(packet,index);
                const Rule gate_at=gate(cfg,at);
                s.score=0;
                if(retry) s.action=u8(mark-SECOND+x>=gate_at.h?USE:LOCAL);
                else if(x>=gate_at.low && x<gate_at.high){
                    s.score=std::int16_t(SECOND+x);
                    s.action=ASK;
                } else s.action=u8(x>=gate_at.high?USE:LOCAL);
            } else if(s.action==USE){
                if(slot>=timeout) return 7;
                s.action=ASK;
                s.score=FIRST;
            } else {
                if(s.action==ASK && slot+1>=timeout) s.action=LOCAL;
                // Only unvalidated pilot rejections reach this branch. receive() has
                // not reset or clamped the signed evidence on this terminal event.
                if(t<N/2 && s.action==LOCAL && restart==EARLY) {
                    const int y=int(s.score);
                    if(y<=-3*k || y>k) return 8;
                    permit=y<=threshold+slope*(slot+1-4);
                }
            }
        }
    }
    return 0;
}
