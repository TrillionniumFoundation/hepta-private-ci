// Shadow-only receiver. Reuse the exact frozen admission implementation for every segment.
#include "../student_teacher_likelihood/device.cc"

namespace {
constexpr int STATIC=0,HARD=1,MONITOR=2;

struct Mode {
    u16 limit;
    u8 period;
    u8 kind;
};
static_assert(sizeof(Mode)==4);
Mode parse(const u8* raw) { return Mode{u16(raw[0]+256*raw[1]),raw[2],raw[3]}; }

static int update(State* state,int previous,int value,int rank,int tag,const u8* packet,Mode mode) {
    if(!state->ok) return LOCAL;
    if(previous==ASK && state->action==USE) state->score=0;
    if(value!=USE || mode.kind==STATIC) return value;
    int x=state->score;
    if(mode.kind==HARD) --x;
    else {
        const int code=total(rank,tag);
        if(code<0 || code>=KEYS) return cancel(state);
        x+=jump(packet,code);
        if(x>0) x=0;
    }
    if(x<=-int(mode.limit)) {
        state->action=LOCAL;
        state->score=0;
    } else state->score=std::int16_t(x);
    return USE;  // evidence affects only the following panel
}
}

extern "C" int watch(const u8* packet,int size,int k,const u8* spec,int length,
                     const u16* ranks,const u8* tags,const u8* ready,
                     int periods,int nodes,u8* needs,u8* actions) {
    if(validate(packet,size,k) || !spec || length!=4 || !ranks || !tags || !ready ||
       !needs || !actions || periods<1 || nodes<1 || nodes>48) return 1;
    const Mode m=parse(spec);
    if(!(m.period==32 || m.period==64) || m.kind>MONITOR || m.limit>2140 ||
       (m.limit==0)!=(m.kind==STATIC) || (m.kind==HARD && m.limit>m.period)) return 2;
    for(int i=0;i<periods;i++) for(int a=0;a<nodes;a++){
        State s{};
        for(int j=0;j<N;j++){
            const int pos=j%m.period;
            const auto n=(std::size_t(i)*N+j)*nodes+a;
            const u64 epoch=u64(i)*2+u64(j/m.period);
            if(j==0 || (pos==0 && s.ok)) start(&s,epoch,packet,k);
            const int mode=request(&s,epoch,pos);
            needs[n]=u8(mode);
            if(mode==LOCAL){
                actions[n]=u8(receive(&s,epoch,pos,packet,0,0,0));
                continue;
            }
            const int value=receive(&s,epoch,pos,packet,ranks[n],tags[n],ready[n]);
            actions[n]=u8(update(&s,mode,value,ranks[n],tags[n],packet,m));
        }
    }
    return 0;
}
