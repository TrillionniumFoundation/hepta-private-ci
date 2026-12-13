/* Compile beside host.c. Only valid for the complete four-by-eight action family. */
#include "host.c"

enum { WORDS = 4096 / 64 };
static U membership[4][8][WORDS];
typedef struct {
    uint16_t hits[4][8], best[4];
    B active[4];
    U allowed[4][WORDS];
} State;

int initialize(void) {
    memset(membership, 0, sizeof(membership));
    for (int j = 0; j < 4096; ++j) {
        int code = (3510 + j * 4051) & 4095;
        for (int i = 0; i < 4; ++i)
            membership[i][(code >> (3*i)) & 7][j/64] |= 1ULL << (j%64);
    }
    return sizeof(membership);
}

static int winner(const State *s) {
    for (int w = 0; w < WORDS; ++w) {
        U mask = s->allowed[0][w] & s->allowed[1][w] & s->allowed[2][w] & s->allowed[3][w];
        if (mask != 0) return 64*w + __builtin_ctzll(mask);
    }
    abort();
}

static void learn(State *s, int ctx, const B *v, const I y, Reward reward) {
    int top = 0;
    B active = 0;
    for (int k = 0; k < 8; ++k) {
        int score = (int)reward(s->hits[ctx][k], v[k], y);
        s->hits[ctx][k] = score;
        if (score > top) {
            top = score;
            active = 0;
        }
        if (score == top) active |= 1 << k;
    }
    s->best[ctx] = top;
    if (active == s->active[ctx]) return;
    s->active[ctx] = active;
    memset(s->allowed[ctx], 0, sizeof(s->allowed[ctx]));
    for (int k = 0; k < 8; ++k) {
        if ((active >> k) & 1) {
            for (int w = 0; w < WORDS; ++w)
                s->allowed[ctx][w] |= membership[ctx][k][w];
        }
    }
}

int compact(void **entry, int arm, int requested, const B *raw, const B *labels,
            int n, int m, B *wire, U *latency, U *stat) {
    if (requested != 4096 || arm != SHARED || n < 1 || m < 1 || n+m > 480) return 0;
    Sense sense = (Sense)entry[0];
    Head head = (Head)entry[1];
    Reward reward = (Reward)entry[2];
    Gate gate = (Gate)entry[3];
    Guard guard = (Guard)entry[4];
    Settle settle = (Settle)entry[5];
    U cpu = now(CLOCK_THREAD_CPUTIME_ID);
    U start = now(CLOCK_MONOTONIC), cut = 0, calls = 0;
    State s = {0};
    memset(s.allowed, 255, sizeof(s.allowed));
    memset(s.active, 255, sizeof(s.active));
    int baseline = 0;
    I running = 0, cal[6] = {0}, wallet = 1;
    for (int t = 0; t < n+m; ++t) {
        if (t == n) {
            baseline = (int)gate(cal[0],cal[1],cal[2],cal[3],cal[4],cal[5]);
            running = cal[baseline];
            cut = now(CLOCK_MONOTONIC);
        }
        U begin = t >= n ? now(CLOCK_MONOTONIC) : 0;
        assert(raw[t] < 128);
        B v[8];
        for (int j = 0; j < 6; ++j) v[j] = (raw[t] >> j) & 1;
        v[7] = raw[t] >> 6;
        int ctx = sense(v[0],v[1],v[2],v[3],v[4],v[5],v[7]);
        v[6] = ctx & 1;
        I emitted = 0;
        if (t >= n) {
            int best = s.best[0]+s.best[1]+s.best[2]+s.best[3];
            int chosen = -1;
            I proposal = v[baseline];
            if (best > running) {
                chosen = winner(&s);
                int code = (3510 + 4051*chosen) & 4095;
                proposal = head(ctx,code&7,(code>>3)&7,(code>>6)&7,(code>>9)&7,
                                v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7]);
                ++calls;
            }
            emitted = guard(wallet,proposal,v[baseline]);
            B *w = wire+5*(t-n);
            w[0] = (chosen+1)&255;
            w[1] = (chosen+1)>>8;
            w[2] = v[baseline];
            w[3] = proposal;
            w[4] = emitted;
        }
        I y = labels[t];
        assert(y <= 1);
        if (t < n) {
            for (int k=0;k<6;++k) cal[k] = reward(cal[k],v[k],y);
        } else {
            wallet = settle(wallet,emitted,v[baseline],y);
            assert(wallet >= 0);
            running = reward(running,v[baseline],y);
        }
        learn(&s,ctx,v,y,reward);
        if (t>=n) latency[t-n]=now(CLOCK_MONOTONIC)-begin;
    }
    U end = now(CLOCK_MONOTONIC);
    stat[0]=cut-start; stat[1]=end-cut;
    stat[2]=now(CLOCK_THREAD_CPUTIME_ID)-cpu;
    stat[3]=n+m; stat[4]=calls; stat[5]=8*(n+m); stat[6]=sizeof(s);
    return 1;
}
