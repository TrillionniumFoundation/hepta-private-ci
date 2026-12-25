/* Matched native caller. One program, same inputs, one byte per output decision. */
#include <stddef.h>
#include <stdint.h>

extern uint64_t read_gate(uint64_t policy, uint64_t group, uint64_t width, uint64_t left);
extern uint64_t read_batch(uint64_t policy, uint64_t frame, uint64_t width, uint64_t left);

typedef struct {
    uint64_t policy, width, left, n, begin, first;
} Request;

static inline uint64_t scalar_c(uint64_t policy, uint64_t g, uint64_t width, uint64_t left) {
    if (policy > UINT32_MAX || g < 4 || g > 31 || !width || width > 64 || left > 131072)
        return UINT64_MAX;
    if (!((policy >> g) & 1)) return 0;
    return left >= width ? width : UINT64_MAX;
}

static inline uint64_t block_c(uint64_t policy, uint64_t frame, uint64_t width, uint64_t left) {
    uint64_t len = frame >> 60;
    if (policy > UINT32_MAX || !len || len > 12 || !width || width > 64 || left > 131072)
        return UINT64_MAX;
    uint64_t list = frame & ((UINT64_C(1) << 60) - 1);
    uint64_t bits = 0;
    for (size_t j = 0; j < len; ++j) {
        uint64_t g = list & 31;
        if (g < 4) return UINT64_MAX;
        if ((policy >> g) & 1) {
            if (left < width) return UINT64_MAX;
            bits |= UINT64_C(1) << j;
            left -= width;
        }
        list >>= 5;
    }
    return list ? UINT64_MAX : bits;
}

/* Only use the prevalidated caller-owned arrays assembled by batch_gate.py.
   No external buffers cross the HIA boundary. Modes 0/1 are scalar C/HIA,
   2/3 include packing, 4/5 consume prepacked words. */
uint64_t measure(uint64_t mode, const Request *jobs, uint64_t size, const uint8_t *keys,
                 const uint64_t *frames, uint8_t *actions) {
    uint64_t charged = 0;
    for (size_t j = 0; j < size; ++j) {
        const Request task = jobs[j];
        uint64_t left = task.left;
        if (mode < 2) {
            for (size_t k = 0; k < task.n; ++k) {
                uint64_t group = keys[task.begin+k];
                uint64_t cost = mode ? read_gate(task.policy,group,task.width,left)
                                     : scalar_c(task.policy,group,task.width,left);
                if (cost > left) return UINT64_MAX;
                left -= cost;
                actions[task.begin+k] = (uint8_t)(cost != 0);
            }
        } else {
            for (size_t k = 0; k < task.n; k += 12) {
                uint64_t len = task.n - k < 12 ? task.n-k : 12;
                uint64_t frame = len << 60;
                if (mode < 4) {
                    for (size_t i = 0; i < len; ++i) {
                        uint64_t key = keys[task.begin+k+i];
                        if (key > 31) return UINT64_MAX;
                        frame |= key << (5*i);
                    }
                } else {
                    frame = frames[task.first+k/12];
                }
                uint64_t bits = mode & 1 ? read_batch(task.policy,frame,task.width,left)
                                         : block_c(task.policy,frame,task.width,left);
                if (bits >> len) return UINT64_MAX;
                for (size_t i = 0; i < len; ++i) {
                    actions[task.begin+k+i] = (uint8_t)((bits >> i) & 1);
                }
                uint64_t charge = (uint64_t)__builtin_popcountll(bits)*task.width;
                if (charge > left) return UINT64_MAX;
                left -= charge;
            }
        }
        charged += task.left-left;
    }
    return charged;
}
