#include <stddef.h>
#include <stdint.h>

/* The trusted array wrapper performs bounds checks and iteration only. */
typedef uint32_t (*Mixer)(uint32_t, uint32_t, uint32_t);

int apply_pixels(Mixer mixer, const uint8_t *p, const uint8_t *q, uint8_t *out,
                 size_t n, uint32_t k) {
    if (!mixer || !p || !q || !out || (n != 3072 && n != 12288) || k > 8)
        return -1;
    for (size_t j = 0; j < n; ++j) {
        uint32_t v = mixer(p[j], q[j], k);
        if (v > 255)
            return -2;
        out[j] = (uint8_t)v;
    }
    return 0;
}

int verify_pixels(Mixer mixer) {
    if (!mixer)
        return -1;
    for (unsigned input = 0; input < 1u << 24; ++input) {
        const uint8_t p = input >> 16, q = input >> 8, k = input;
        uint32_t ref = k > 8 ? 256 : ((8 - k)*p + k*q + 4)/8;
        if (mixer(p,q,k) != ref)
            return -2;
    }
    return 0;
}
