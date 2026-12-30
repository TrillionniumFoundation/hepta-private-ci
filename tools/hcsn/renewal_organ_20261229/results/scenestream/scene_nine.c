#include "scene_bridge.c"
/* One actor (1), nine rooms. No gate-actor substitutions are required. */
int nine(field_fn f,const uint64_t *weights,const Row *p,size_t n,uint8_t *answers){
    if(!n||n>4096)return 1;
    Row v[4096];uint16_t blocks[456];size_t m=0;
    memcpy(v,p,48*n);
    for(size_t i=0;i<n;i++){
        if(p[i].op==16||p[i].op==19)return 2;
        if(p[i].op!=17)continue;
        if(i+8>=n||p[i].d!=482||p[i].x!=481||p[i].g!=1||p[i].k!=26)return 3;
        for(size_t j=1;j<=8;j++){
            Row h=p[i+j];
            if(h.op!=16||h.d!=481||h.x!=26+j||h.g!=1||h.k!=26+j||h.t!=p[i].t)return 4;
        }
        blocks[m++]=(uint16_t)i;
        i+=8;
    }
    for(unsigned b=1;b<=9;b++){
        for(size_t h=0;h<m;h++){
            Row *z=v+blocks[h];
            z[0].k=25+b;
            for(unsigned j=1;j<=8;j++)z[j].k=z[j].x=25+j+(j>=b);
        }
        uint64_t state[1536]={0};
        if(f(v,48*n,weights,512,state,12288))return 5;
        uint64_t prev=state[3*482];
        if(!prev&&state[3]==25+b)prev=state[4];
        if(!legal(prev))return 6;
        answers[b-1]=(uint8_t)room(prev);
    }
    return 0;
}
int nine_read(room_fn r,uint32_t code,uint8_t *answers){
    if(code<=18){memset(answers,0,9);return 0;}
    uint64_t in[10],out[9];
    in[0]=code;
    for(unsigned i=1;i<=9;i++)in[i]=16*i+10;
    if(r(in,80,out,72))return 1;
    for(unsigned i=0;i<9;i++){
        if((out[i]&mask)!=code||out[i]>>48>9)return 2;
        answers[i]=(uint8_t)(out[i]>>48);
    }
    return 0;
}
