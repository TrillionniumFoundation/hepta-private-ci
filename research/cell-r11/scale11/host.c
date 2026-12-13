/* Single-thread host. HIA supplies the perception, head, credit and budget kernels. */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef int64_t I;
typedef uint64_t U;
typedef uint8_t B;
typedef I (*Sense)(I,I,I,I,I,I,I);
typedef I (*Head)(I,I,I,I,I,I,I,I,I,I,I,I,I);
typedef I (*Reward)(I,I,I);
typedef I (*Gate)(I,I,I,I,I,I);
typedef I (*Guard)(I,I,I);
typedef I (*Settle)(I,I,I,I);

enum Arm { NO_CHANGE, FIXED, LEARNED, SINGLE, SHARED, DUPLICATED, LESION, ZERO };
typedef struct {
    B read[4];
    B vote;
    uint16_t hit;
} Cell;

static U now(clockid_t clock) {
    struct timespec ts;
    if (clock_gettime(clock, &ts) != 0) abort();
    return (U)ts.tv_sec * 1000000000ULL + (U)ts.tv_nsec;
}

int run(void **entry, int arm, int requested, const B *raw, const B *labels, int n,
        int m, B *wire, U *latency, U *stat) {
    if (requested < 1 || requested > 4096 || arm < 0 || arm > ZERO ||
        n < 1 || m < 1 || n + m > 480) return 0;
    Sense sense = (Sense)entry[0];
    Head head = (Head)entry[1];
    Reward reward = (Reward)entry[2];
    Gate gate = (Gate)entry[3];
    Guard guard = (Guard)entry[4];
    Settle settle = (Settle)entry[5];
    const int k = arm == NO_CHANGE ? 0 : (arm == SINGLE ? 1 : requested);
    U cpu = now(CLOCK_THREAD_CPUTIME_ID);
    U start = now(CLOCK_MONOTONIC);
    Cell *cells = k ? calloc(k, sizeof(Cell)) : NULL;
    if (k && !cells) return 0;
    for (int j = 0; j < k; ++j) {
        int code = (3510 + j * 4051) & 4095;
        for (int l = 0; l < 4; ++l) cells[j].read[l] = (code >> (3*l)) & 7;
    }
    I cal[6] = {0};
    int base = -1, incumbent = -1;
    I best_baseline = 0, wallet = 1;
    U encodes = 0, uses = 0, updates = 0, cut = 0;
    for (int t = 0; t < n + m; ++t) {
        if (t == n) {
            base = (int)gate(cal[0],cal[1],cal[2],cal[3],cal[4],cal[5]);
            best_baseline = cal[base];
            if (arm == FIXED) {
                I best = best_baseline;
                for (int j = 0; j < k; ++j) {
                    if (cells[j].hit > best) {
                        best = cells[j].hit;
                        incumbent = j;
                    }
                }
            }
            cut = now(CLOCK_MONOTONIC);
        }
        U begin = t >= n ? now(CLOCK_MONOTONIC) : 0;
        assert(raw[t] < 128);
        B b[7];
        for (int j = 0; j < 7; ++j) b[j] = (raw[t] >> j) & 1;
        int chosen = -1;
        int lo = 0, hi = k;
        if (t >= n && arm == FIXED) {
            lo = incumbent < 0 ? 0 : incumbent;
            hi = incumbent < 0 ? 0 : incumbent + 1;
            chosen = incumbent;
        }
        if (t >= n && arm == SINGLE) chosen = 0;
        I ctx = 0;
        if (arm != DUPLICATED && hi > lo) {
            ctx = sense(b[0],b[1],b[2],b[3],b[4],b[5],b[6]);
            ++encodes;
        }
        I best = best_baseline;
        for (int j = lo; j < hi; ++j) {
            if (arm == DUPLICATED) {
                ctx = sense(b[0],b[1],b[2],b[3],b[4],b[5],b[6]);
                ++encodes;
            }
            B *c = cells[j].read;
            I v = head(arm == LESION ? 0 : ctx,c[0],c[1],c[2],c[3],
                       b[0],b[1],b[2],b[3],b[4],b[5],ctx & 1,b[6]);
            assert(v == 0 || v == 1);
            cells[j].vote = (B)v;
            ++uses;
            if (t >= n && arm != FIXED && arm != SINGLE && cells[j].hit > best) {
                best = cells[j].hit;
                chosen = j;
            }
        }
        I fallback = 0, emitted = 0;
        if (t >= n) {
            if (arm == ZERO) chosen = -1;
            fallback = b[base];
            I proposal = chosen < 0 ? fallback : cells[chosen].vote;
            emitted = arm == LEARNED || arm == NO_CHANGE ?
                      proposal : guard(wallet, proposal, fallback);
            B *w = wire + (t-n)*5;
            w[0] = (chosen + 1) & 255;
            w[1] = (chosen + 1) >> 8;
            w[2] = fallback;
            w[3] = proposal;
            w[4] = emitted;
        }
        /* Labels become visible after the output record for t is complete. */
        const I y = labels[t];
        assert(y <= 1);
        if (t < n) {
            for (int j = 0; j < 6; ++j) cal[j] = reward(cal[j], b[j], y);
        } else {
            if (arm != LEARNED && arm != NO_CHANGE) {
                wallet = settle(wallet, emitted, fallback, y);
                assert(wallet >= 0);
            }
            best_baseline = reward(best_baseline, fallback, y);
        }
        if (t < n || (arm != FIXED && arm != SINGLE)) {
            for (int j = 0; j < k; ++j) {
                cells[j].hit = reward(cells[j].hit, cells[j].vote, y);
                ++updates;
            }
        }
        if (t >= n) latency[t-n] = now(CLOCK_MONOTONIC) - begin;
    }
    U end = now(CLOCK_MONOTONIC);
    free(cells);
    stat[0] = cut - start;
    stat[1] = end - cut;
    stat[2] = now(CLOCK_THREAD_CPUTIME_ID) - cpu;
    stat[3] = encodes;
    stat[4] = uses;
    stat[5] = updates;
    stat[6] = k * sizeof(Cell);
    return 1;
}
