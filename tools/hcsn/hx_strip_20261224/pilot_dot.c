#include <stdint.h>
#include <stddef.h>
#include <limits.h>

extern uint64_t pilot_dot(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);

#define B (UINT64_C(1) << 60)
#define R (INT64_C(1) << 26)
#define MASK ((UINT64_C(1) << 27) - 1)
#define CAP ((UINT64_C(1) << 54) - 1)

static inline uint64_t reference(const uint64_t *p, uint64_t carry) {
    if (carry < B / 2 || carry > B + B / 2)
        return 0;
    int64_t acc = (int64_t)carry;
    for (int i = 0; i < 5; ++i) {
        if (p[i] > CAP)
            return 0;
        int64_t x = (int64_t)(p[i] & MASK) - R;
        int64_t y = (int64_t)(p[i] >> 27) - R;
        acc += x * y;
    }
    return (uint64_t)acc;
}

// Inputs are already packed. The caller owns (rows,70) and (rows,) disjoint buffers.
int eval70(const uint64_t *p, int64_t *out, size_t rows, int hia) {
    if (!p || !out || !rows || rows > SIZE_MAX / (70 * sizeof(*p)))
        return -1;
    for (size_t i = 0; i < rows; ++i) {
        uint64_t a = B;
        for (size_t k = 0; k < 70; k += 5, p += 5) {
            a = hia ? pilot_dot(p[0], p[1], p[2], p[3], p[4], a) : reference(p, a);
            if (!a)
                return -2;
        }
        out[i] = (int64_t)a - (int64_t)B;
    }
    return 0;
}

int cases5(const uint64_t *p, uint64_t *out, size_t rows, int hia) {
    if (!p || !out || !rows || rows > SIZE_MAX / (6 * sizeof(*p)))
        return -1;
    for (size_t i = 0; i < rows; ++i, p += 6)
        out[i] = hia ? pilot_dot(p[0], p[1], p[2], p[3], p[4], p[5]) : reference(p, p[5]);
    return 0;
}
