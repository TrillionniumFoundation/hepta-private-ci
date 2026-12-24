#include <stdint.h>
#include <stddef.h>

extern uint64_t rest_filter(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);

static inline uint64_t ordinary(uint64_t a, uint64_t b, uint64_t c,
                                uint64_t d, uint64_t e, uint64_t f) {
    if (a > (1u << 27) || b > (1u << 27) || c > (1u << 27) ||
        d > (1u << 27) || e > (1u << 31) || f > (1u << 31))
        return UINT32_MAX;
    return (73739316668399616ull + a * 14336244828ull +
            (134217728ull - b) * 4889065332ull + c * 255329084ull +
            (134217728ull - d) * 252258976ull +
            (4294967296ull - e - f) * 422751210ull) >> 31;
}

// Per-stream layout. The caller owns contiguous buffers with rows * frames words.
int filter_blocks(const uint32_t *input, uint32_t *output, size_t rows, size_t frames, int hia) {
    if (!input || !output || !rows || frames == 0 || rows > SIZE_MAX / sizeof(*input) / frames)
        return -1;
    for (size_t i = 0; i < rows; ++i) {
        uint64_t b = 1u << 26, c = b, d = b, e = 1u << 30, f = e;
        for (size_t t = 0; t < frames; ++t) {
            uint64_t a = input[i * frames + t];
            uint64_t q = hia ? rest_filter(a, b, c, d, e, f) : ordinary(a, b, c, d, e, f);
            if (q > (1u << 31))
                return -2;
            output[i * frames + t] = (uint32_t)q;
            d = c;
            c = b;
            b = a;
            f = e;
            e = q;
        }
    }
    return 0;
}
