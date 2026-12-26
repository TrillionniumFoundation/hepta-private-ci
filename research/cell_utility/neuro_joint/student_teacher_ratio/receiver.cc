// Reuse the immutable prior model and ordered role fields. The host supplies
// only a pinned survey roster and decisions about observation permissions.
#include "../student_teacher_survey/receiver.cc"

namespace {
static i64 cutoff(const u8* data){
    const auto x=read_unsigned(data,8);
    if(x==u64(OFF) || x<(u64(1)<<30)) return i64(x);
    if((~x)<(u64(1)<<30)) return -1-i64(~x);
    return OFF+1;
}
static int symbol(const u8* grid,int value){
    int j=0;
    while(j<7 && value>field(grid,j)) ++j;
    return j;
}
}

extern "C" int ratio_history(const u8* packet,int size,const u8* cfg,int length,
                              int count,const u16* epoch,const u8* slot,const u16* ranks,
                              const u8* tags,const u8* complete,const u8* permitted,
                              int future,int drift,int same_model,i64* out) {
    if(!out) return 0;
    *out=0;
    if(!cfg || !epoch || !slot || !ranks || !tags || !complete || !permitted ||
       length!=166 || cfg[0]!=9 || validate(packet,size,535)) return 0;
    const int n=field(cfg,1);
    if((n!=16 && n!=64 && n!=256 && n!=1024 && n!=1653 && n!=4096) || count!=2*n) return 0;
    if((future!=64 && future!=256 && future!=1024 && future!=4096 && future!=16384) ||
       read_unsigned(cfg+4,4)!=u64(future) || same_model!=1) return 0;
    const int shift=cfg[1];
    if((shift!=0 && shift!=2 && shift!=5 && shift!=10 && shift!=25) ||
       drift<0 || drift>shift) return 0;
    const i64 low=cutoff(cfg+8), high=cutoff(cfg+16);
    if(low>OFF || high>OFF ||
       (low!=OFF && high!=OFF && low>=high)) return 0;
    const u8* grid=cfg+24;
    if(field(grid,0)!=0 || field(grid,6)!=2139) return 0;
    for(int i=1;i<7;i++) if(field(grid,i-1)>field(grid,i)) return 0;
    for(int i=0;i<64;i++){
        const int term=jump(grid+14,i);
        if(term < -4095 || term>4095) return 0;
    }
    int first=0;
    int sum=0;
    for(int j=0;j<count;j++){
        if(epoch[j]!=j/2 || slot[j]!=32+(j%2) || complete[j]!=1 || permitted[j]!=1) return 0;
        const int index=total(ranks[j],tags[j]);
        if(index<0 || index>=KEYS) return 0;
        const int x=symbol(grid,1070+jump(packet,index));
        if(j%2==0) first=x;
        else sum+=jump(grid+14,8*first+x);
    }
    // 4096 * 4095 < 2^24. Comparing after widening retains disabled sentinels.
    *out=sum;
    if(i64(sum)>=high) return 90;
    return i64(sum)>=low?75:0;
}
