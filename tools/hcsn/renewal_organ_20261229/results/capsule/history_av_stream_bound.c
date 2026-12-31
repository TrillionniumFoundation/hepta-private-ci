/* Exact extremal search for early release of a 33-tick HIA timing field. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#include <string.h>
#include <assert.h>
typedef uint64_t U;
static unsigned count(U x){return (unsigned)__builtin_popcountll(x);}
static int pass(U w,unsigned n,unsigned d){
    U mask=((U)1<<n)-1;
    for(unsigned i=0;i<8;i++)
        for(unsigned j=i+1;j<9;j++)if(count(((w>>i)^(w>>j))&mask)<d)return 0;
    return 1;
}
static void print(U w){
    printf("%" PRIu64,w);
    for(unsigned d=1;d<=18;d++){
        unsigned n=d;
        while(n<33 && !pass(w,n,d))n++;
        printf(" %u",n);
    }
    puts("");
}
int main(void){
    U seventeen=0,early=0;
    for(U w=0;w<(U)1<<25;w+=2){
        if(!pass(w,17,9))continue;
        seventeen++;
        for(U prefix=w;prefix<(U)1<<33;prefix+=((U)1<<25)){
            for(unsigned odd=0;odd<10;odd++){
                U p=odd?((U)1<<(odd-1)):0;
                U suffix=(prefix^p^(p>>1))&255;
                U mark=prefix|(suffix<<33);
                if(pass(mark,33,18))early++;
            }
        }
    }
    U cnt4=0,cnt6=0,cnt7=0,attempts=0,valid=0;
    for(U w=0;w<(U)1<<12;w+=2){
        if(!pass(w,4,1))continue;
        cnt4++;
        for(U a=w;a<(U)1<<14;a+=((U)1<<12)){
            cnt6+=pass(a,6,3);
            for(U b=a;b<(U)1<<15;b+=((U)1<<14)){
                if(!pass(b,7,3))continue;
                cnt7++;
                /* At most one window can have a different parity. The eight parity changes
                   determine positions 33 to 40 from positions 0 to 7 of the original word. */
                for(U prefix=b;prefix<(U)1<<33;prefix+=((U)1<<15)){
                    for(unsigned odd=0;odd<10;odd++){
                        U p=odd?((U)1<<(odd-1)):0;
                        U suffix=(prefix^p^(p>>1))&255;
                        U mark=prefix|(suffix<<33);
                        attempts++;
                        if(!pass(mark,33,18))continue;
                        valid++;
                        print(mark);
                    }
                }
            }
        }
    }
    printf("early %" PRIu64 " %" PRIu64 "\n",seventeen,early);
    printf("sizes %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",cnt4,cnt6,cnt7,attempts,valid);
}
