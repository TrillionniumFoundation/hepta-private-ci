#include "scene_bridge.c"
/* Skip only the algebraically known all-zero predecessor tables.
   A single known room h has fast32 code 2h-1 or 2h. */
int sparse(room_fn r,const uint32_t *codes,uint8_t *answer,uint64_t *calls){
    uint64_t in[11],out[10];
    for(unsigned j=0;j<10;j++)in[j+1]=16*j+10;
    for(unsigned a=0;a<25;a++){
        uint32_t c=codes[a];
        if(c<=18){
            memset(answer+10*a,0,10);
            if(c&1)answer[10*a]=(uint8_t)((c+1)>>1);
            continue;
        }
        in[0]=c;
        if(r(in,88,out,80))return 1;
        (*calls)++;
        for(unsigned j=0;j<10;j++){
            if((out[j]&mask)!=c || out[j]>>48>9)return 2;
            answer[10*a+j]=(uint8_t)(out[j]>>48);
        }
    }
    return 0;
}
/* Legacy implementation may have non-room content in the two history slots.
   Return raw token IDs and count those specializations without coercion. */
int legacy(field_fn f,const uint64_t *weights,const Row *p,size_t n,
               uint8_t *ans,uint64_t *stats){
    if(n>4096)return 1;
    Row v[4096];uint16_t blocks[456];size_t m=0;
    if(n)memcpy(v,p,48*n);
    for(size_t i=0;i<n;i++){
        if(p[i].op==16||p[i].op==19)return 2;
        if(p[i].op!=17)continue;
        if(i+8>=n || p[i].d!=482 || p[i].x!=481 || p[i].g!=1 || p[i].k!=26)return 3;
        for(size_t l=1;l<=8;l++){
            Row t=p[i+l];
            if(t.op!=16 || t.d!=481 || t.g!=1 || t.x!=26+l || t.k!=26+l || t.t!=p[i].t)return 4;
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
            uint64_t prev=state[3*482];
            if(!prev && state[3*a]==b+25){
                prev=state[3*a+1];stats[1]+=prev!=0;
            }
            stats[3]+=!legal(prev);if(prev>255)return 6;
            ans[9*(a-1)+b-1]=(uint8_t)prev;
            stats[2]+=n!=0;
        }
    }
    return 0;
}
