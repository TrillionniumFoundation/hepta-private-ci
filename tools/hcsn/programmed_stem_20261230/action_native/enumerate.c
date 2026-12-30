/* Independent finite-domain checker. One worker. All inputs are validated by the Python driver. */
#include <stdint.h>
#include <limits.h>
typedef uint32_t (*whole)(uint32_t,uint32_t,uint32_t,uint32_t);
typedef uint32_t (*piece)(uint32_t,uint32_t,uint32_t,uint32_t,uint32_t);
typedef struct {uint64_t items,sum,sum2;uint32_t low,high;} totals;
static inline int update(totals *t,int expect,uint32_t a,uint32_t b) {
    if(expect<=0||a!=(uint32_t)expect||b!=a)return 1;
    t->items++;t->sum+=a;t->sum2+=(uint64_t)a*a;
    if(a<t->low)t->low=a;
    if(a>t->high)t->high=a;
    return 0;
}
static inline int bit(int f,int j) {return (f>>j)&1;}
int web(whole a, whole b, piece u, piece v, uint32_t role, uint32_t tag,
        const int32_t *w, totals *t) {
    if(role>=6)return 2;
    for(int f=0; f<(1<<17);++f){
        int z=12289;
        for(int i=0;i<15;i++)z+=w[i]*bit(f,i);
        z+=w[16]*bit(f,15)+w[17]*bit(f,16);
        for(int c=0;c<64;c++) {
            int expected=z+c*w[15];
            if(update(t,expected,a(role,tag,f,c),b(role,tag,f,c)))return 3;
            if(u(role,tag,f,c,0)!=(uint32_t)expected||v(role,tag,f,c,0)!=(uint32_t)expected)return 4;
        }
    }
    return 0;
}
int android_part(piece a, piece b, uint32_t tag, int right, const int32_t *w, totals *t) {
    if(right!=0&&right!=1)return 2;
    const int columns[2][7]={{0,3,4,5,6,1,2},{7,8,9,11,12,10,13}};
    const int *idx=columns[right];
    for(int mask=0;mask<32;mask++) {
        int z=12289;
        for(int j=0;j<5;j++)z+=w[idx[j]]*bit(mask,j);
        for(int i=0;i<=(right?3:100);i++)for(int j=0;j<=(right?92:100);j++){
            int value=z+i*w[idx[5]]+j*w[idx[6]];
            if(update(t,value,a(6,tag,mask,i,j),b(6,tag,mask,i,j)))return 3;
        }
    }
    return 0;
}
int mobile(whole a,whole b,uint32_t tag,const int32_t *w,
           int first,int end,totals *t) {
    if(first<0||end>1024||first>=end)return 2;
    const int boolean[10]={0,3,4,5,6,7,8,9,11,12};
    for(int f=first;f<end;f++){
        int z=12289;
        for(int j=0;j<10;j++)z+=w[boolean[j]]*bit(f,j);
        for(int x=0;x<=100;x++)for(int y=0;y<=100;y++)for(int k=0;k<=3;k++){
            int v=z+x*w[1]+y*w[2]+k*w[10];
            uint32_t word=x+(y<<7)+(k<<14);
            for(int r=0;r<=92;r++) {
                uint32_t c=word+((uint32_t)r<<16);
                if(update(t,v+r*w[13],a(6,tag,f,c),b(6,tag,f,c)))return 3;
            }
        }
    }
    return 0;
}
