// Stateful shadow adapter. Each endpoint observes its own letter and its peer rank only.
// Actual user permission and delivery are outside this simulator.
#include "../student_teacher_rollin/receiver.cc"
#include <algorithm>
#include <vector>
#include <new>

namespace {
constexpr int K=535, PEOPLE=48;
struct Node {
    State s;
    bool permit,committed,second;
    u8 call,need;
};

struct Session {
    int periods,slot,theta,slope;
    bool retry,pending,ended;
    std::vector<u8> packet,control;
    std::vector<Node> nodes;
    std::vector<u8> request_type;
    const u8* policy(bool second)const{return control.data()+1+(second?3+7*control[3]:0);}
    int fail(){ended=true;return 0;}
    int ask(Node& n,int i){
        State& s=n.s;
        if(slot==32 && retry && s.ok && !s.pending && s.action==LOCAL && !n.committed && n.permit){
            n.second=true;
            start(&s,2*u64(i)+1,packet.data(),K);
        }
        const int position=slot-(n.second?32:0);
        const int call=request(&s,2*u64(i)+n.second,position);
        const bool first=call==ASK && s.score==FIRST;
        const bool check=call==ASK && s.score>=SECOND-2*K && s.score<=SECOND+2*K;
        if(n.committed && call==ASK) return -1;
        const bool use=n.committed;
        n.committed=call==USE;
        n.call=u8(call);
        n.need=u8(use?USE:n.committed?5:first?3:check?4:call);
        return n.need;
    }
    int apply(Node& n,int i,int rank,int tag,bool ok){
        State& s=n.s;
        if(n.need && !ok){
            n.committed=false;
            cancel(&s);
            return 0;
        }
        const int position=slot-(n.second?32:0);
        const u64 epoch=2*u64(i)+n.second;
        const u8* cfg=policy(n.second);
        if(n.call==LOCAL){
            receive(&s,epoch,position,packet.data(),0,0,0);
            return n.need==USE;
        }
        const int mark=s.score;
        const bool first=n.need==3,again=n.need==4;
        if(first || again) s.score=0;
        const int response=receive(&s,epoch,position,packet.data(),rank,tag,1);
        const Mode mode{u16(cfg[0]+256*cfg[1]),N,MONITOR};
        update(&s,n.call,response,rank,tag,packet.data(),mode);
        if(!s.ok){n.committed=false;return 0;}
        if(n.call!=ASK) return n.need==USE;
        const int timeout=cfg[2];
        if(first || again){
            const int at=position-int(again);
            const int j=total(rank,tag);
            if(at<1 || at>timeout || j<0 || j>=KEYS) return -1;
            const int x=jump(packet.data(),j);
            const Rule h=gate(cfg,at);
            s.score=0;
            if(again) s.action=u8(mark-SECOND+x>=h.h?USE:LOCAL);
            else if(x>=h.low && x<h.high){
                s.score=std::int16_t(SECOND+x);
                s.action=ASK;
            } else s.action=u8(x>=h.high?USE:LOCAL);
        } else if(s.action==USE){
            if(position>=timeout) return -1;
            s.action=ASK;
            s.score=FIRST;
        } else {
            if(s.action==ASK && position+1>=timeout) s.action=LOCAL;
            if(slot<32 && s.action==LOCAL && retry){
                if(s.score<=-3*K || s.score>K) return -1;
                n.permit=s.score<=theta+slope*(position+1-4);
            }
        }
        return 0;
    }
};

bool setup(Session& z,const u8* packet,int size,const u8* ctl,int len,int count){
    if(!ctl || count<=0 || count>4096 || validate(packet,size,K) ||
       decision(packet,K,0,0)!=ASK || (len!=53 && len!=79)) return false;
    z.retry=ctl[0]==EARLY;
    if((z.retry && len!=79) || (!z.retry && (len!=53 || ctl[0]!=CLOSED))) return false;
    if(ctl[3]!=7 || !valid_rule(ctl+1,52,K)) return false;
    if(z.retry){
        if(ctl[55]!=3 || !valid_rule(ctl+53,24,K)) return false;
        const int code=ctl[77]+256*ctl[78];
        z.theta=(code&4095)-1605;
        z.slope=(code>>12)-16*int(code>=32768);
        if(!((z.theta==-454 && z.slope==6)||(z.theta==-286 && z.slope==0))) return false;
    }
    z.packet.assign(packet,packet+size);
    z.control.assign(ctl,ctl+len);
    z.periods=count;
    z.nodes.resize(count*PEOPLE);
    z.request_type.resize(count);
    for(int i=0;i<count;i++)
        for(int j=0;j<PEOPLE;j++) start(&z.nodes[i*PEOPLE+j].s,u64(2*i),packet,K);
    return true;
}
}

extern "C" void* allocate_session(const u8* packet,int size,const u8* ctl,int len,int count){
    auto* z=new(std::nothrow) Session{};
    if(!z) return nullptr;
    try {if(setup(*z,packet,size,ctl,len,count)) return z;}
    catch(...){delete z;return nullptr;}
    delete z;
    return nullptr;
}

extern "C" void release_session(void* context){delete static_cast<Session*>(context);}
extern "C" int node_bytes(){return sizeof(Node);}
extern "C" int session_bytes(){return sizeof(Session);}

extern "C" int ask_session(void* context,int slot,int count,u8* needs){
    if(!context) return 0;
    Session& z=*static_cast<Session*>(context);
    if(!needs || z.ended || z.pending || slot!=z.slot || count!=z.periods || slot>=N) return z.fail();
    for(int i=0;i<count;i++){
        int code=-1;
        for(int j=0;j<PEOPLE;j++){
            const int got=z.ask(z.nodes[i*PEOPLE+j],i);
            if(got<0 || (j && got!=code)) return z.fail();
            code=got;
        }
        z.request_type[i]=needs[i]=u8(code);
    }
    z.pending=true;
    return 1;
}

extern "C" int apply_session(void* context,int slot,int count,const u16* peers,const u8* tags,
                             const u8* ready,u8* use,u8* received){
    if(!context) return 0;
    Session& z=*static_cast<Session*>(context);
    if(!peers || !tags || !ready || !use || !received || z.ended || !z.pending ||
       slot!=z.slot || count!=z.periods || slot>=N) return z.fail();
    for(int i=0;i<count;i++){
        bool ok=ready[i]==1 && z.request_type[i];
        const int index=i*PEOPLE;
        int key=-1,counts[4]={0,0,0,0};
        if(ok){
            for(int j=0;j<PEOPLE;j++){
                const int k=total(peers[index+j],tags[index+j]);
                if(k<0 || (j && key!=k)){ok=false;break;}
                key=k;
                counts[tags[index+j]]++;
            }
            const int a=counts[0],b=a+counts[1],c=b+counts[2];
            if(a+square(b)+cube(c)!=key) ok=false;
        }
        int current=-1;
        for(int j=0;j<PEOPLE;j++){
            const int got=z.apply(z.nodes[index+j],i,ok?peers[index+j]:0,ok?tags[index+j]:0,ok);
            if(got<0 || (j && got!=current)) return z.fail();
            current=got;
        }
        received[i]=u8(ok);
        use[i]=u8(current);
    }
    z.pending=false;
    z.slot++;
    return 1;
}
