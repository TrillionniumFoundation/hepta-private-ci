/* Batch driver for the retained HIA u64 mass_q24 primitive. No native
 * multiply of feature by weight here. Signed products use two nonnegative banks.
 * Called only with the fixed array layouts checked in head.py. */
#include <stdint.h>
#include <stddef.h>
#include <limits.h>
#include <string.h>

#define Q (INT64_C(1) << 24)
#define S (UINT64_C(1) << 48)
enum { WIDTH = 192, HEADS = 810, CLASSES = 10, BATCH_LIMIT = 4096 };
typedef uint64_t (*mass_fn)(uint64_t, uint64_t, uint64_t);
typedef struct { uint64_t low, middle, high; } bank;

static inline uint64_t mag(int64_t x) {
    /* The caller checked the profile before allowing any negation. */
    return x < 0 ? (uint64_t)(-x) : (uint64_t)x;
}

static inline uint64_t value(bank b) {
    return b.low + (b.middle << 24) + (b.high << 48);
}

int paired_batch(mass_fn mass, size_t n, const int64_t *rows, const int64_t *weights,
                 const int64_t *biases, const uint8_t *labels, int64_t *scores,
                 int64_t *class_scores, uint16_t *prototypes, uint8_t *predictions,
                 uint64_t *stats) {
    if (!mass || !rows || !weights || !biases || !labels || !scores ||
        !class_scores || !prototypes || !predictions || !stats ||
        n == 0 || n > BATCH_LIMIT) return 1;
    uint32_t seen = 0;
    for (size_t j = 0; j < HEADS; ++j) {
        if (labels[j] >= CLASSES) return 2;
        seen |= 1u << labels[j];
        if (biases[j] < -64*Q || biases[j] > 64*Q) return 3;
    }
    if (seen != (1u << CLASSES)-1) return 4;
    for (size_t i = 0; i < WIDTH*HEADS; ++i) {
        if (weights[i] < -4*Q || weights[i] > 4*Q) return 5;
    }
    for (size_t i = 0; i < WIDTH*n; ++i) {
        if (rows[i] < -8*Q || rows[i] > 8*Q) return 6;
    }

    uint64_t bias_calls = 0, low_calls = 0, cross_calls = 0, high_calls = 0;
    uint64_t carries = 0, negative = 0, proto_ties = 0, class_ties = 0;
    for (size_t r = 0; r < n; ++r) {
        int64_t *out = scores + r*HEADS;
        int64_t *by_class = class_scores + r*CLASSES;
        for (size_t c = 0; c < CLASSES; ++c) by_class[c] = INT64_MIN;
        const int64_t *x = rows + r*WIDTH;
        int64_t best = INT64_MIN;
        size_t first = 0;
        unsigned tied = 0;
        for (size_t j = 0; j < HEADS; ++j) {
            bank sums[2] = {{0,0,0},{0,0,0}};
            const int64_t *w = weights + j*WIDTH;
            uint64_t b = mag(biases[j]);
            bank *a = &sums[biases[j] < 0];
            a->low = mass(Q, b & (Q-1), 0);
            a->middle = mass(Q, b >> 24, 0);
            bias_calls += 2;
            for (size_t i = 0; i < WIDTH; ++i) {
                unsigned sign = (x[i] < 0) != (w[i] < 0);
                negative += sign;
                a = &sums[sign];
                uint64_t u = mag(x[i]), v = mag(w[i]);
                uint64_t ul = u & (Q-1), uh = u >> 24;
                uint64_t vl = v & (Q-1), vh = v >> 24;
                uint64_t z = mass(ul, vl, a->low);
                ++low_calls;
                a->low = z & (S-1);
                a->high += z >> 48;
                carries += z >> 48;
                if (uh) {
                    a->middle = mass(uh, vl, a->middle);
                    ++cross_calls;
                }
                if (vh) {
                    a->middle = mass(ul, vh, a->middle);
                    ++cross_calls;
                }
                if (uh && vh) {
                    a->high = mass(uh, vh, a->high);
                    ++high_calls;
                }
            }
            uint64_t pos = value(sums[0]), neg = value(sums[1]);
            if (pos + neg > UINT64_C(6208)*S) return 7;
            int64_t score = (int64_t)pos - (int64_t)neg;
            out[j] = score;
            if (score > by_class[labels[j]]) by_class[labels[j]] = score;
            if (score > best) {
                first = j;
                best = score;
                tied = 1;
            } else if (score == best) {
                ++tied;
            }
        }
        prototypes[r] = (uint16_t)first;
        proto_ties += tied > 1;
        unsigned class_first = 0, class_count = 0;
        for (unsigned c = 0; c < CLASSES; ++c) {
            if (by_class[c] == best) {
                if (class_count == 0) class_first = c;
                ++class_count;
            }
        }
        class_ties += class_count > 1;
        predictions[r] = (uint8_t)class_first;
    }
    const uint64_t counters[] = {bias_calls,low_calls,cross_calls,high_calls,carries,
                                  negative,proto_ties,class_ties};
    memcpy(stats,counters,sizeof counters);
    return 0;
}
