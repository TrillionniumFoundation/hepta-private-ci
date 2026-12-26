/* Visit every legal phase. Compare native output with an additive reference. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

extern uint64_t reserve(uint32_t profile, uint32_t cursor);

static const uint32_t row[3][17] = {
    {0,0,1,0,1,0,1,0,1,0,0,0,2,0,0,0,2},
    {0,0,1,0,1,0,0,0,2,0,0,0,2,0,0,0,2},
    {0,0,1,0,1,0,1,0,0}
};

int main(int argc, char **argv) {
    if (argc != 2 || argv[1][1] || argv[1][0] < '0' || argv[1][0] > '2') return 2;
    const uint32_t k = (uint32_t)(argv[1][0] - '0');
    const uint32_t period = UINT32_C(1) << (29+k);
    uint32_t loc = 0, kind = 0, clock_state = 0;
    uint64_t rem = 0, bins[3] = {0,0,0};
    int64_t balance = 0, largest = 0, draw = 0, lowest = 0;
    clock_t start = clock();
    for (uint32_t t = 0; t < period; ++t) {
        uint32_t units = 0;
        if (k == 2) {
            if (loc == 0) {
                rem += 20442694;
                kind = rem >= 126322567;
                if (kind) rem -= 126322567;
                if (period-t == 9) kind = 2;
            }
            units = row[kind][loc];
            if (++loc == 17) loc=0;
        } else {
            rem += 252645135;
            if (rem >= period) {
                rem -= period;
                units = 1+k;
            }
        }
        if (clock_state != t) return 3;
        uint64_t result = reserve(k, clock_state);
        clock_state = (uint32_t)(result >> 32);
        if ((uint32_t)result != units) {
            fprintf(stderr,"phase %" PRIu32 " got %" PRIu64 "\n",t,result);
            return 4;
        }
        ++bins[units];
        balance += 8 - 17*(int64_t)units;
        if (balance < lowest) lowest=balance;
        if (balance > largest) largest=balance;
        if (largest-balance > draw) draw=largest-balance;
    }
    if (clock_state || lowest < 0) return 5;
    uint32_t bad[4][2] = {{k, period}, {k, UINT32_MAX}, {k+3,0}, {UINT32_MAX,period-1}};
    for (int i=0; i<4; ++i)
        if (reserve(bad[i][0],bad[i][1])!=UINT64_MAX) return 6;
    printf("{\"class\":%" PRIu32 ",\"period\":%" PRIu32
           ",\"counts\":[%" PRIu64 ",%" PRIu64 ",%" PRIu64
           "],\"balance\":%" PRId64 ",\"min\":%" PRId64 ",\"max\":%" PRId64
           ",\"drawdown\":%" PRId64 ",\"invalid\":4,\"cpu\":%.6f}\n",
           k,period,bins[0],bins[1],bins[2],balance,lowest,largest,draw,
           (double)(clock()-start)/CLOCKS_PER_SEC);
    return 0;
}
