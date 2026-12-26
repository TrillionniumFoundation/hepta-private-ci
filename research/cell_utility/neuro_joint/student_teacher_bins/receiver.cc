// Host pins one of the published configurations before the local recommendation.
// This stage never issues a permission or modifies the previous future controller.
#include <algorithm>
#include "../student_teacher_rollin/receiver.cc"

namespace {
struct Matrix {
    int x[8],y[7],z[72];
    int term(int a,int b)const{
        return z[8*(std::lower_bound(x,x+8,a)-x)+(std::lower_bound(y,y+7,b)-y)];
    }
};
static_assert(4095LL*4096<(1<<24));

bool decode(const u8* cfg,int bytes,Matrix& table){
    if(!cfg || bytes!=166 || cfg[0]!=13 || cfg[24]!=120) return false;
    int pos=25*8;
    auto read=[&](int size){
        unsigned result=0;
        for(int i=0;i<size;i++,pos++) result|=unsigned((cfg[pos>>3]>>(pos&7))&1)<<i;
        return int(result);
    };
    auto edges=[&](int* axis,int n){
        for(int j=0;j<n;j++){
            axis[j]=read(12);
            if(axis[j]>2139 || (j && axis[j]<=axis[j-1])) return false;
        }
        return true;
    };
    if(!edges(table.x,8) || !edges(table.y,7)) return false;
    for(int& z:table.z){
        const int word=read(13);
        z=word<4096?word:word-8192;
        if(z==-4096) return false;
    }
    return pos==166*8-12 && read(12)==0;
}

int walk(const u8* packet,const Matrix& model,const u16* ranks,const u8* tags,int count,
         std::int32_t* debug,i64& sum){
    sum=0;
    for(int j=0;j<count;j++){
        const int p=total(ranks[2*j],tags[2*j]), q=total(ranks[2*j+1],tags[2*j+1]);
        if(p<0 || p>=KEYS || q<0 || q>=KEYS) return 0;
        const int z=model.term(1070+jump(packet,p),1070+jump(packet,q));
        if(debug) debug[j]=z;
        sum+=z;
    }
    return 1;
}
}

extern "C" int matrix_size(){return int(sizeof(Matrix));}

// Offline comparison only. Return no recommendation.
extern "C" int all_terms(const u8* packet,int size,const u8* cfg,int length,int n,
                         const u16* ranks,const u8* tags,std::int32_t* out){
    Matrix table{};
    i64 total=0;
    if(!ranks || !tags || !out || n<1 || n>4096 || validate(packet,size,535) ||
       !decode(cfg,length,table)) return 0;
    return walk(packet,table,ranks,tags,n,out,total);
}

extern "C" int split_history(const u8* packet,int size,const u8* cfg,int length,
                              int count,const u16* epoch,const u8* slot,const u16* ranks,
                              const u8* tags,const u8* complete,const u8* permitted,
                              int future,int drift,int same_model,i64* out){
    if(!out) return 0;
    *out=0;
    Matrix table{};
    if(!epoch || !slot || !ranks || !tags || !complete || !permitted ||
       !decode(cfg,length,table) || validate(packet,size,535)) return 0;
    const int n=field(cfg,1);
    if((n!=16 && n!=64 && n!=256 && n!=1024 && n!=1290 && n!=1625 && n!=4096) || count!=2*n) return 0;
    if((future!=64 && future!=256 && future!=1024 && future!=4096 && future!=16384) ||
       read_unsigned(cfg+4,4)!=u64(future) || same_model!=1) return 0;
    const int shift=cfg[1];
    if((shift!=0 && shift!=2 && shift!=5 && shift!=10 && shift!=25) ||
       drift<0 || drift>shift) return 0;
    const i64 low=cutoff(cfg+8),high=cutoff(cfg+16);
    if(low>OFF || high>OFF || (low!=OFF && high!=OFF && low>=high)) return 0;
    for(int j=0;j<count;j++)
        if(epoch[j]!=j/2 || slot[j]!=32+j%2 || complete[j]!=1 || permitted[j]!=1) return 0;
    i64 points=0;
    if(!walk(packet,table,ranks,tags,n,nullptr,points)) return 0;
    *out=points;
    return points>=high?90:points>=low?75:0;
}
