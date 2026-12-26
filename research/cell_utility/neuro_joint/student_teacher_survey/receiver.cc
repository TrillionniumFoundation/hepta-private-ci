// Local shadow receiver. The host pins the published plan and validates permissions.
#include "../student_teacher_slope/device.cc"

namespace {
using i64=std::int64_t;
constexpr i64 OFF=i64(1)<<60;
static u64 read_unsigned(const u8* z,int bytes){
    u64 x=0;
    for(int i=bytes-1;i>=0;i--) x=256*x+z[i];
    return x;
}
static int field(const u8* z,int j){
    return int(read_unsigned(z+2*j,2));
}
static int point(const u8* cfg,int delta){
    if(cfg[0]==7) return delta>0;
    const int i=delta+1070;
    const u8* map=cfg+24;
    const u8* p=map+268;
    if(i==field(p,2)) return field(p,3);
    if(i==field(p,4)) return field(p,5);
    return 65535*((map[i/8]>>(i%8))&1);
}
}

// Six explicit role-and-time fields per paid board. The host supplies them
// under a single pre-assigned history, ordered by epoch and then by slot.
extern "C" int historical(const u8* packet,int size,const u8* cfg,int length,
                            int count,const u16* epoch,const u8* slot,const u16* ranks,
                            const u8* tags,const u8* complete,const u8* permitted,
                            int future,int drift,int same_model,i64* out) {
    if(!out) return 0;
    *out=0;
    if(!cfg || !epoch || !slot || !ranks || !tags || !complete || !permitted ||
       (length!=24 && length!=304) || validate(packet,size,535)) return 0;
    const int n=field(cfg,1);
    if((n!=16 && n!=64 && n!=256 && n!=1024 && n!=4096) || count!=2*n) return 0;
    if((future!=64 && future!=256 && future!=1024 && future!=4096 && future!=16384) ||
       read_unsigned(cfg+4,4)!=u64(future) || same_model!=1) return 0;
    const int shift=cfg[1];
    if((shift!=0 && shift!=2 && shift!=5 && shift!=10 && shift!=25) ||
       drift<0 || drift>shift) return 0;
    const auto low=read_unsigned(cfg+8,8), high=read_unsigned(cfg+16,8);
    if(!low || !high || low>u64(OFF) || high>u64(OFF) ||
       (low!=u64(OFF) && high!=u64(OFF) && low>=high)) return 0;
    int a=1,b=0;
    if(cfg[0]==6 && length==304){
        const auto map=cfg+24;
        const auto p=map+268;
        a=field(p,0); b=field(p,1);
        const int i=field(p,2),j=field(p,4);
        if(a<=b || i>=j || j>2140 || (map[267]&224) || (map[i/8]>>(i%8)&1)
           || (map[j/8]>>(j%8)&1)) return 0;
    } else if(cfg[0]!=7 || length!=24) return 0;
    i64 sum=0;
    int first=0;
    for(int j=0;j<count;j++){
        if(epoch[j]!=j/2 || slot[j]!=32+(j%2) || complete[j]!=1 || permitted[j]!=1) return 0;
        const int index=total(ranks[j],tags[j]);
        if(index<0 || index>=KEYS) return 0;
        const int x=point(cfg,jump(packet,index));
        if(j%2==0) first=a-x;
        else sum+=i64(first)*i64(x-b);
    }
    // Up to 4096 products, both factors bounded by 65535. |sum| < 2^44.
    *out=sum;
    if(sum>=i64(high)) return 90;
    return sum>=i64(low)?75:0;
}

extern "C" int key_for(int rank,int tag){
    return total(rank,tag);
}
