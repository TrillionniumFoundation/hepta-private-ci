/* Portable little-endian decoder for one local lab transaction. No data-dependent code. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <openssl/sha.h>

enum { N=8, M=16, BYTES=1428 };
typedef struct { int32_t p[9]; } Program;
typedef struct { int32_t id; Program a,b; } Pair;
typedef struct { int code,value; } Answer;
typedef struct { int32_t rows[N][4]; Pair req[M]; } Frame;
static const char prefix[]="{\"authority\":\"DENY_ALL\",\"external_actions\":0,\"ok\":";
static int between(int val,int lo,int hi){return val>=lo && val<=hi;}
static int valid(int col,int val){
    const int lo[]={101,11,0,2000},hi[]={108,13,100,2099};
    return between(col,0,3) && between(val,lo[col],hi[col]);
}
static int32_t next32(const unsigned char **cursor){
    const unsigned char *p=*cursor;
    uint32_t v=(uint32_t)p[0] | ((uint32_t)p[1]<<8) | ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
    *cursor+=4;
    return v<=INT32_MAX?(int32_t)v:(int32_t)((int64_t)v-INT64_C(4294967296));
}
static int grammar(const int32_t *p){
    if(p[0]==-1){
        for(int i=1;i<9;i++) if(p[i]!=-1)return 0;
        return 1;
    }
    if(p[3]==-1){
        if(p[4]!=-1 || p[5]!=0)return 0;
    } else if(!between(p[3],1,3) || !between(p[4],0,2) || !valid(p[3],p[5]))return 0;
    if(p[0]==6)return p[1]==-1 && between(p[2],2,3) && p[6]==1 &&
        valid(0,p[7]) && valid(0,p[8]) && p[7]!=p[8];
    if(!between(p[1],0,3) || p[8]!=0)return 0;
    switch(p[0]){
        case 0:case 1:return between(p[2],2,3) && between(p[6],1,5) && !p[7];
        case 2:case 3:return p[2]==-1 && between(p[6],1,5) && !p[7];
        case 4:case 5:return p[2]==-1 && p[6]==1 && valid(0,p[7]);
        default:return 0;
    }
}
static int decode(const unsigned char *input,Frame *f){
    const unsigned char *p=input;
    const unsigned char pin[]={0x05,0x2c,0xef,0x9d,0x46,0x12,0x1c,0x38,0xe8,0x5d,0x16,0x72,0x57,0xd0,0x71,0x87,0x46,0x22,0x81,0x43,0x7f,0xeb,0xe0,0x7d,0xaa,0x94,0x2e,0xdb,0x73,0x83,0x27,0x2f};
    unsigned char digest[32];
    if(!SHA256(input,BYTES-32,digest) || memcmp(input+BYTES-32,digest,32))return 0;
    if(memcmp(p,"HTRBR001",8) || memcmp(p+8,pin,32))return 0;
    p+=40;
    if(next32(&p)!=N || next32(&p)!=4 || next32(&p)!=M)return 0;
    for(int i=0;i<N;i++){
        for(int j=0;j<4;j++){
            int v=next32(&p);
            if(!valid(j,v))return 0;
            f->rows[i][j]=v;
        }
        for(int j=0;j<i;j++)if(f->rows[i][0]==f->rows[j][0])return 0;
    }
    for(int i=0;i<M;i++){
        Pair *r=&f->req[i];
        r->id=next32(&p);
        if(!between(r->id,1,9999))return 0;
        for(int j=0;j<i;j++)if(r->id==f->req[j].id)return 0;
        for(int j=0;j<9;j++)r->a.p[j]=next32(&p);
        for(int j=0;j<9;j++)r->b.p[j]=next32(&p);
        if(!grammar(r->a.p)||!grammar(r->b.p))return 0;
    }
    return p==input+BYTES-32;
}
static Answer solve(const Frame *f,int j){
    const int32_t *p=f->req[j].a.p,*other=f->req[j].b.p;
    const int32_t *sel[N];
    int n=0,ia=-1,ib=-1;
    Answer no={3,0};
    if(p[0]<0 || other[0]<0)return (Answer){1,0};
    for(int i=0;i<9;i++)if(p[i]!=other[i])return (Answer){2,0};
    for(int i=0;i<N;i++){
        const int32_t *r=f->rows[i];
        if(p[3]!=-1){
            int d=r[p[3]]-p[5];
            if((p[4]==0 && d!=0) || (p[4]==1 && d<=0) || (p[4]==2 && d>=0))continue;
        }
        if(r[0]==p[7])ia=n;
        if(r[0]==p[8])ib=n;
        sel[n++]=r;
    }
    int out=p[1],key=p[2],rank=p[6],idx=-1;
    if(p[0]<=1){
        int ceiling=p[0]?INT32_MIN:INT32_MAX;
        for(int t=0;t<rank;t++){
            int count=0,best=p[0]?INT32_MAX:INT32_MIN;
            for(int i=0;i<n;i++){
                int v=sel[i][key];
                if(p[0]?(v<=ceiling):(v>=ceiling))continue;
                if(v==best)count++;
                else if(p[0]?(v<best):(v>best)){best=v;idx=i;count=1;}
            }
            if(!count)return no;
            if(t+1==rank && count>1)return (Answer){4,0};
            ceiling=best;
        }
    } else if(p[0]==2)idx=rank-1;
    else if(p[0]==3)idx=n-rank;
    else {
        if(ia<0)return no;
        if(p[0]==6){
            if(ib<0)return no;
            return (Answer){0,abs(sel[ia][key]-sel[ib][key])};
        }
        idx=ia+(p[0]==4?1:-1);
    }
    if(idx<0 || idx>=n)return no;
    return (Answer){0,sel[idx][out]};
}
typedef struct{int n,id[M],value[M];} Journal;
static int put(Journal *j,int id,int v){
    for(int i=0;i<j->n;i++)if(j->id[i]==id)return 0;
    if(j->n==M)return 0;
    j->id[j->n]=id;j->value[j->n]=v;j->n++;
    return 1;
}
static int run(const Frame *f,Answer *answers){
    Journal log={0};
    int accepted=0;
    for(int pass=0;pass<2;pass++){
        for(int i=0;i<M;i++){
            Answer z=solve(f,i);
            if(!pass)answers[i]=z;
            else if(z.code!=answers[i].code || z.value!=answers[i].value)return -1;
            if(!z.code){
                int id=f->req[i].id;
                if(!put(&log,id,z.value)||put(&log,id,z.value+1))return -1;
            }
        }
        if(!pass)accepted=log.n;
        if(log.n!=accepted)return -1;
        for(int i=M;i-->0;)if(!answers[i].code){
            if(!log.n)return -1;
            int k=--log.n;
            if(log.id[k]!=f->req[i].id || log.value[k]!=answers[i].value)return -1;
            log.id[k]=log.value[k]=0;
        }
        if(log.n!=0)return -1;
    }
    return accepted;
}
int main(void){
    unsigned char raw[BYTES+1];
    Frame f;
    Answer answers[M];
    int accepted=-1;
    if(fread(raw,1,sizeof raw,stdin)==BYTES && feof(stdin) && !ferror(stdin) && decode(raw,&f))
        accepted=run(&f,answers);
    if(accepted<0){printf("%sfalse}\n",prefix);return 0;}
    printf("%strue,\"results\":[",prefix);
    for(int i=0;i<M;i++)printf("%s[%d,%d,%d]",i?",":"",f.req[i].id,answers[i].code,answers[i].value);
    printf("],\"accepted\":%d,\"replays_rejected\":%d,\"undo\":%d,\"passes\":2,\"empty\":true}\n",accepted,2*accepted,2*accepted);
    return 0;
}
