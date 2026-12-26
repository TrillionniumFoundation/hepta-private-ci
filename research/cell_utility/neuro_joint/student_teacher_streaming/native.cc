// Measure only period control. Local synchronous callbacks have no network timing model.
#include "stream.cc"
#include <ctime>
#include <cstring>
#include <memory>

namespace {
constexpr int MAX_BATCH=104;

u64 tick(clockid_t kind){
    timespec stamp{};
    if(clock_gettime(kind,&stamp)!=0) return 0;
    return u64(stamp.tv_sec)*1000000000+u64(stamp.tv_nsec);
}

struct Mailbox {
    int count;
    std::vector<u16> ranks;
    std::vector<u8> tags,valid,need,use,arrive;
    explicit Mailbox(int n):count(n),ranks(n*PEOPLE),tags(n*PEOPLE),
        valid(n),need(n),use(n),arrive(n){}
    void receive_from(const u16* ranked,const u8* letters,int slot){
        for(int i=0;i<count;i++){
            valid[i]=u8(need[i]!=0);
            if(!valid[i]) continue;
            const auto offset=std::size_t(i*N+slot)*PEOPLE;
            std::memcpy(ranks.data()+i*PEOPLE,ranked+offset,sizeof(u16)*PEOPLE);
            std::memcpy(tags.data()+i*PEOPLE,letters+offset,sizeof(u8)*PEOPLE);
        }
    }
};

void reset(Session& z){
    z.ended=false;
    z.pending=false;
    z.slot=0;
    for(int i=0;i<z.periods;i++) for(int j=0;j<PEOPLE;j++){
        auto& node=z.nodes[i*PEOPLE+j];
        node=Node{};
        start(&node.s,2*u64(i),z.packet.data(),K);
    }
}

bool episode(Session* z,const u16* rank,const u8* own,u8* out,Mailbox& box) {
    for(int slot=0;slot<N;slot++){
        if(!ask_session(z,slot,box.count,box.need.data())) return false;
        box.receive_from(rank,own,slot);
        if(!apply_session(z,slot,box.count,box.ranks.data(),box.tags.data(),box.valid.data(),
                          box.use.data(),box.arrive.data())) return false;
        for(int j=0;j<box.count;j++){
            const auto offset=std::size_t(j*N+slot)*3;
            out[offset]=box.need[j];
            out[offset+1]=box.arrive[j];
            out[offset+2]=box.use[j];
        }
    }
    return true;
}

struct Prepared {
    Session control{};
    Mailbox box;
    explicit Prepared(int n):box(n){}
};

bool measure(const u8* packet,int bytes,const u8* cfg,int size,const u16* ranks,const u8* own,
             int periods,int batch,int warm,u8* output,u64* times){
    if(!packet || !cfg || !ranks || !own || !output || !times || periods<1 || periods>MAX_BATCH ||
        (batch!=1 && batch!=periods) || (warm!=0 && warm!=1)) return false;
    std::unique_ptr<Prepared> persistent;
    if(warm){
        persistent=std::make_unique<Prepared>(batch);
        if(!setup(persistent->control,packet,bytes,cfg,size,batch)) return false;
    }
    for(int i=0;i<periods;i+=batch){
        const auto at=std::size_t(i*N)*PEOPLE;
        const auto to=std::size_t(i*N)*3;
        const u64 wall=tick(CLOCK_MONOTONIC),cpu=tick(CLOCK_PROCESS_CPUTIME_ID);
        if(warm){
            reset(persistent->control);
            if(!episode(&persistent->control,ranks+at,own+at,output+to,persistent->box)) return false;
        }else{
            Prepared cold(batch);
            if(!setup(cold.control,packet,bytes,cfg,size,batch)) return false;
            if(!episode(&cold.control,ranks+at,own+at,output+to,cold.box)) return false;
        }
        const auto used=tick(CLOCK_PROCESS_CPUTIME_ID),end=tick(CLOCK_MONOTONIC);
        if(!cpu || !wall || used<cpu || end<wall) return false;
        times[2*(i/batch)]=used-cpu;
        times[2*(i/batch)+1]=end-wall;
    }
    return true;
}
}
extern "C" int native_periods(const u8* packet,int bytes,const u8* cfg,int size,const u16* ranks,
                             const u8* own,int periods,int batch,int warm,u8* output,u64* times){
    try{return int(measure(packet,bytes,cfg,size,ranks,own,periods,batch,warm,output,times));}
    catch(...){return 0;}
}
