/* Equal validation and identical settled codes, changing the per-coordinate debit procedure only. */
#include <stdint.h>
#include <stddef.h>
#include <time.h>

typedef uint64_t (*price_fn)(uint64_t, uint64_t, uint64_t);
static const uint64_t CAP = UINT64_C(16000)*65535*65535;

static inline uint64_t allowed(uint64_t cash, uint64_t lo, uint64_t hi) {
    if (lo>hi || hi>UINT64_C(65535)*65535 || cash>CAP || hi-lo>cash)
        return CAP+1;
    return cash-(hi-lo);
}
__attribute__((noinline)) uint64_t baseline(uint64_t cash,uint64_t lo,uint64_t hi) {
    return allowed(cash,lo,hi);
}

static uint64_t nano(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)) return 0;
    return UINT64_C(1000000000)*t.tv_sec+(uint64_t)t.tv_nsec;
}

/* The caller has already checked the vector lengths and produced the exact square table. */
int price_batch(uint32_t style, price_fn fn, const uint32_t *squares, uint32_t n,
                const uint16_t *x, const uint16_t *y, uint32_t span, uint64_t start,
                uint32_t repeat, uint64_t *stats) {
    if ((span!=255 && span!=65535) || !fn || !squares || !x || !y || !stats || !n ||
         n>16000 || start>CAP || !repeat || repeat>10000 || style>2) return 1;
    uint64_t used=0,hash=0,answer=0,t=nano();
    for (uint32_t j=0;j<repeat;j++) {
        uint64_t cash=start;
        for (uint32_t i=0;i<n;i++) {
            uint32_t a=x[i],b=y[i];
            if (a>span || b>span) return 2;
            if (b<a) {a=span-a; b=span-b;}
            if (style==0) cash=fn(cash,squares[a],squares[b]);
            else if (style==1) cash=allowed(cash,squares[a],squares[b]);
            else cash=allowed(cash,(uint64_t)a*a,(uint64_t)b*b);
            used++;
            if (cash>CAP) break;
        }
        hash+=cash;
        answer=cash;
    }
    uint64_t after=nano();
    if (!t || after<=t) return 3;
    stats[0]=used;
    stats[1]=hash;
    stats[2]=answer;
    stats[3]=after-t;
    return 0;
}
