// The existing ABI and its validation remain available for older configurations.
#include "../student_teacher_ratio/receiver.cc"

namespace {
constexpr int LIMIT=32767;
static_assert(4096LL*LIMIT<(1LL<<27));

static bool valid_grid(const u8* grid,int limit) {
    if(field(grid,0)!=0 || field(grid,6)!=2139) return false;
    for(int i=1;i<7;i++) if(field(grid,i-1)>field(grid,i)) return false;
    for(int i=0;i<64;i++){
        const int term=jump(grid+14,i);
        if(term < -limit || term>limit) return false;
    }
    return true;
}

static bool term_for(const u8* packet,const u8* grid,const u16* ranks,const u8* tags,int& term){
    const int a=total(ranks[0],tags[0]), b=total(ranks[1],tags[1]);
    if(a<0 || a>=KEYS || b<0 || b>=KEYS) return false;
    const int left=symbol(grid,1070+jump(packet,a));
    const int right=symbol(grid,1070+jump(packet,b));
    term=jump(grid+14,8*left+right);
    return true;
}
}

// Offline verifier only, computing every individual value without an approval result.
extern "C" int evaluate_terms(const u8* packet,int size,const u8* cfg,int length,
                              int pairs,const u16* ranks,const u8* tags,std::int32_t* out) {
    if(!cfg || length!=166 || !ranks || !tags || !out || pairs<1 || pairs>4096 ||
       validate(packet,size,535) || (cfg[0]!=10 && cfg[0]!=11) ||
       !valid_grid(cfg+24,cfg[0]==10?4095:LIMIT)) return 0;
    for(int i=0;i<pairs;i++){
        int term=0;
        if(!term_for(packet,cfg+24,ranks+2*i,tags+2*i,term)) return 0;
        out[i]=term;
    }
    return 1;
}

extern "C" int selected_history(const u8* packet,int size,const u8* cfg,int length,
                                 int count,const u16* epoch,const u8* slot,const u16* ranks,
                                 const u8* tags,const u8* complete,const u8* permitted,
                                 int future,int drift,int same_model,i64* out) {
    if(!out) return 0;
    *out=0;
    if(!cfg || !epoch || !slot || !ranks || !tags || !complete || !permitted ||
       length!=166 || (cfg[0]!=10 && cfg[0]!=11) || validate(packet,size,535)) return 0;
    const int n=field(cfg,1);
    const int extra=cfg[0]==10?1649:1650;
    if((n!=16 && n!=64 && n!=256 && n!=1024 && n!=extra && n!=4096) || count!=2*n) return 0;
    if((future!=64 && future!=256 && future!=1024 && future!=4096 && future!=16384) ||
       read_unsigned(cfg+4,4)!=u64(future) || same_model!=1) return 0;
    const int shift=cfg[1];
    if((shift!=0 && shift!=2 && shift!=5 && shift!=10 && shift!=25) ||
       drift<0 || drift>shift) return 0;
    const i64 low=cutoff(cfg+8), high=cutoff(cfg+16);
    if(low>OFF || high>OFF || (low!=OFF && high!=OFF && low>=high)) return 0;
    const u8* grid=cfg+24;
    if(!valid_grid(grid,cfg[0]==10?4095:LIMIT)) return 0;
    i64 sum=0;
    for(int j=0;j<count;j+=2){
        if(epoch[j]!=j/2 || epoch[j+1]!=j/2 || slot[j]!=32 || slot[j+1]!=33 ||
           complete[j]!=1 || complete[j+1]!=1 || permitted[j]!=1 || permitted[j+1]!=1) return 0;
        int term=0;
        if(!term_for(packet,grid,ranks+j,tags+j,term)) return 0;
        sum+=term;
    }
    *out=sum;
    if(sum>=high) return 90;
    return sum>=low?75:0;
}
