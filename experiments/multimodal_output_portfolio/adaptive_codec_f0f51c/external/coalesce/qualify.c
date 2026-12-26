#include <stdint.h>
#include <stdio.h>

extern uint8_t canonical(uint8_t mask, uint8_t src, uint8_t same);

static unsigned expected(unsigned mask, unsigned src, unsigned same) {
    if (mask > 3 || src > 2 || same > 1 || (mask & src) != src)
        return 255;
    if (src == 0 && same != 1)
        return 255;
    return same ? 0 : src;
}

int main(void) {
    unsigned counts[256] = {0};
    for (unsigned i = 0; i < 1u << 24; ++i) {
        uint8_t mask = i >> 16, src = i >> 8, same = i;
        uint8_t got = canonical(mask, src, same);
        if (got != expected(mask, src, same)) {
            fprintf(stderr, "mismatch %u %u %u %u\n", mask, src, same, got);
            return 1;
        }
        counts[got]++;
    }
    printf("%u %u %u %u\n", counts[0], counts[1], counts[2], counts[255]);
    return 0;
}
