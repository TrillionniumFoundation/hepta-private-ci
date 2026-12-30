/* Fixed eventfield/room9 bridge. Both function pointers point to the verified
   unmodified HIA shared libraries. Little-endian x86_64. No file I/O. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef uint64_t (*field_fn)(const void *,size_t,const void *,size_t,void *,size_t);
typedef uint64_t (*room_fn)(const void *,size_t,void *,size_t);
typedef struct { uint64_t op,d,x,g,k,t; } Row;
_Static_assert(sizeof(Row)==48,"six u64 words");
static inline uint64_t room(uint64_t x){return x==0 ? 0 : x-25;}
static inline int legal(uint64_t x){return x==0 || (x>=26 && x<=34);}
static const uint64_t mask=(1ULL<<48)-1;

/* No query or subject enters this routine. state, code, first are the retained
   scene, 25 compressed histories, and 21*4 optional order witnesses respectively.
   All buffers must be zero initialized. */
int scan(field_fn f,room_fn r,const uint64_t *weights,const Row *p,size_t n,
         uint64_t *state,uint32_t *codes,uint16_t *first,uint64_t *stats){
    if(n>4096)return 1;
    size_t i=0;
    while(i<n){
        uint64_t t=p[i].t;
        if(!t || t>65535 || (i && p[i-1].t>=t))return 2;
        size_t j=i;
        uint32_t seen=0;
        while(j<n && p[j].t==t){
            if(p[j].op==16 || p[j].op==17 || p[j].op==19)return 3;
            if(p[j].d>0 && p[j].d<=25)seen|=1u<<(p[j].d-1);
            if(p[j].op==1){
                if(p[j].d<54||p[j].d>57||!p[j].x||p[j].x>21)return 4;
                size_t idx=(p[j].x-1)*4+p[j].d-54;
                if(!first[idx])first[idx]=(uint16_t)t;
            }
            j++;
        }
        if(f(p+i,(j-i)*48,weights,512,state,12288))return 5;
        stats[0]++;
        while(seen){
            unsigned s=(unsigned)__builtin_ctz(seen);
            seen&=seen-1;
            const uint64_t *v=state+3*(s+1);
            if(v[2]!=t)continue; /* no change since previous event group */
            if(!legal(v[0]))return 6;
            uint64_t packet[2]={codes[s],room(v[0])},out=0;
            if(r(packet,16,&out,8))return 7;
            if((out>>48)!=packet[1] || (out&mask)>UINT32_MAX)return 8;
            stats[1]++;stats[2]+=packet[1]==0;
            codes[s]=(uint32_t)(out&mask);
        }
        i=j;
    }
    return 0;
}

/* Postprocessing may request all subjects and all rooms without rereading p. */
int expand(room_fn r,const uint32_t *codes,const uint64_t *state,uint8_t *answer){
    uint64_t in[11],out[10];
    for(unsigned i=0;i<10;i++)in[i+1]=16*i+10;
    for(unsigned a=0;a<25;a++){
        in[0]=codes[a];
        if(r(in,88,out,80))return 1;
        for(unsigned i=0;i<10;i++){
            if((out[i]&mask)!=codes[a] || out[i]>>48>9)return 2;
            answer[10*a+i]=(uint8_t)(out[i]>>48);
        }
        if(room(state[3*(a+1)])!=answer[10*a])return 3;
    }
    return 0;
}

/* Build the original target-specific streams by substitution in the fixed
   canonical template, then actually call the original HIA for every pair.
   Returns all 25*9 results in row-major order, without accessing compressed state. */
int specialize(field_fn f,const uint64_t *weights,const Row *p,size_t n,
               uint8_t *ans,uint64_t *stats){
    if(n>4096)return 1;
    Row v[4096];uint16_t blocks[456];size_t m=0;
    if(n)memcpy(v,p,48*n);
    for(size_t i=0;i<n;i++){
        if(p[i].op==16||p[i].op==19)return 2;
        if(p[i].op!=17)continue;
        if(i+8>=n || p[i].d!=493 || p[i].x!=492 || p[i].g!=1 || p[i].k!=26)return 3;
        for(size_t l=1;l<=8;l++){
            Row t=p[i+l];
            if(t.op!=16 || t.d!=492 || t.g!=1 || t.x!=26+l || t.k!=26+l || t.t!=p[i].t)return 4;
        }
        blocks[m++]=(uint16_t)i;
        i+=8;
    }
    stats[0]=m;
    for(unsigned b=1;b<=9;b++){
        for(size_t h=0;h<m;h++){
            Row *z=v+blocks[h];
            z[0].k=25+b;
            for(unsigned j=1;j<=8;j++)z[j].k=z[j].x=25+j+(j>=b);
        }
        for(unsigned a=1;a<=25;a++){
            for(size_t h=0;h<m;h++){
                Row *z=v+blocks[h];for(unsigned j=0;j<=8;j++)z[j].g=a;
            }
            uint64_t state[1536]={0};
            if(n && f(v,48*n,weights,512,state,12288))return 5;
            uint64_t prev=state[3*493];
            if(!prev && state[3*a]==b+25){
                prev=state[3*a+1];stats[1]+=prev!=0;
            }
            if(!legal(prev))return 6;
            ans[9*(a-1)+b-1]=(uint8_t)room(prev);
            stats[2]+=n!=0;
        }
    }
    return 0;
}
