/* Prevalidated scalar HIA debit, applied to exact prefix sums. */
#include "debit_timing.c"

__attribute__((noinline)) uint64_t aggregate(uint64_t cash,uint64_t lo,uint64_t hi) {
    if (lo>hi || hi>CAP || cash>CAP || hi-lo>cash) return CAP+1;
    return cash-(hi-lo);
}

static inline void totals(const uint16_t *x,const uint16_t *y,const uint32_t *tab,
                          uint32_t start,uint32_t length,uint32_t span,
                          uint64_t *before,uint64_t *after) {
    uint64_t low=0,high=0;
    for (uint32_t j=start;j<start+length;j++) {
        uint32_t a=x[j],b=y[j];
        /* Input validity was checked once before the first call. */
        if (b<a) {a=span-a; b=span-b;}
        low+=tab[a];
        high+=tab[b];
    }
    *before=low;
    *after=high;
}

int blocks(price_fn fn,const uint32_t *tab,uint32_t n,const uint16_t *x,
           const uint16_t *y,uint32_t span,uint64_t start,uint32_t repeat,
           uint32_t width,uint64_t *stats) {
    if (!fn || !tab || !x || !y || !stats || !width || width>16000 ||
        start>CAP || !n || n>16000 || !repeat || repeat>10000 ||
        (span!=255 && span!=65535)) return 1;
    uint64_t clock=nano(),count=0,visited=0,hash=0,answer=0;
    for (uint32_t rep=0;rep<repeat;rep++) {
        for (uint32_t j=0;j<n;j++) if (x[j]>span || y[j]>span) return 2;
        uint64_t cash=start;
        uint32_t pos=0;
        while (pos<n) {
            uint32_t len=n-pos<width?n-pos:width;
            uint64_t low,high;
            totals(x,y,tab,pos,len,span,&low,&high);
            uint64_t next=fn(cash,low,high);
            count++;
            if (next==CAP+1) {
                /* Empty prefix fits, whole block is unaffordable. */
                uint32_t left=0,right=len;
                while (left+1<right) {
                    uint32_t middle=(left+right)/2;
                    totals(x,y,tab,pos,middle,span,&low,&high);
                    uint64_t v=fn(cash,low,high);
                    count++;
                    if (v==CAP+1) right=middle;
                    else left=middle;
                }
                pos+=right;
                cash=next;
                break;
            }
            if (next>cash) return 3;
            cash=next;
            pos+=len;
        }
        hash+=cash;
        visited+=pos;
        answer=cash;
    }
    uint64_t after=nano();
    if (!clock || after<=clock) return 4;
    stats[0]=visited;
    stats[1]=hash;
    stats[2]=answer;
    stats[3]=after-clock;
    stats[4]=count;
    return 0;
}
