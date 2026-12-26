// Reuse the same frozen student and future state machine. Version 12 changes
// the permitted history lengths and roster. It does not change the increments.
#include "../student_teacher_round/receiver.cc"

extern "C" int suffix_history(const u8* packet,int size,const u8* cfg,int length,
                               int count,const u16* epoch,const u8* slot,const u16* ranks,
                               const u8* tags,const u8* complete,const u8* permitted,
                               int future,int drift,int same_model,i64* out) {
    if(!out) return 0;
    *out=0;
    if(!cfg || !epoch || !slot || !ranks || !tags || !complete || !permitted ||
       length!=166 || cfg[0]!=12 || validate(packet,size,535)) return 0;
    const int n=field(cfg,1);
    if((n!=16 && n!=64 && n!=256 && n!=1024 && n!=1625 && n!=4096) || count!=2*n) return 0;
    if((future!=64 && future!=256 && future!=1024 && future!=4096 && future!=16384) ||
       read_unsigned(cfg+4,4)!=u64(future) || same_model!=1) return 0;
    const int shift=cfg[1];
    if((shift!=0 && shift!=2 && shift!=5 && shift!=10 && shift!=25) ||
       drift<0 || drift>shift) return 0;
    const i64 low=cutoff(cfg+8), high=cutoff(cfg+16);
    if(low>OFF || high>OFF || (low!=OFF && high!=OFF && low>=high)) return 0;
    const u8* grid=cfg+24;
    if(!valid_grid(grid,4095)) return 0;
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
