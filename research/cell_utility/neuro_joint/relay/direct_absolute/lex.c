#include <stdint.h>
#include <string.h>

static uint64_t load(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, sizeof v);
    return v;
}

static void put(uint8_t *p, uint64_t word) {
    memcpy(p, &word, sizeof word);
}

static unsigned nibble(const uint8_t *p, int j) {
    return (p[j >> 1] >> ((j & 1) * 4)) & 15;
}

#define PROTOTYPE(name) uint32_t name(const uint8_t *table, uint64_t tl, \
    const uint8_t *meta, uint64_t ml, const uint8_t *data, uint64_t dl, \
    uint8_t *dst, uint64_t ol)

PROTOTYPE(pack_lex) {
    (void)meta;
    if (tl!=911 || ml!=8 || dl!=128 || ol!=138) return 0;
    unsigned bit = 16;
    for (int j=0; j<256; j+=32) {
        uint64_t sums = 0;
        for (int i=j; i<j+32; ++i) {
            unsigned d = nibble(data,i);
            if (d==8) return 0;
            sums += load(table+8*d);
        }
        unsigned best = 0;
        for (unsigned k=1; k<4; ++k)
            if ((uint16_t)(sums>>(k*16))<(uint16_t)(sums>>(best*16))) best=k;
        put(dst, load(dst) | ((uint64_t)best<<(j/16)));
        for (int i=j; i<j+32; ++i) {
            uint64_t option = load(table+128+128*best+8*nibble(data,i));
            uint8_t *ptr = dst+(bit>>3);
            put(ptr, load(ptr) | ((option>>8)<<(bit&7)));
            bit += option&255;
        }
    }
    return bit;
}

PROTOTYPE(unpack_lex) {
    (void)meta;
    if (tl!=911 || ml!=8 || dl!=138 || ol!=128) return 0;
    unsigned bit = 16;
    uint64_t modes = load(data);
    for (unsigned j=0; j<256; ++j) {
        unsigned k = (modes>>(2*(j/32)))&3;
        uint64_t word = load(data+(bit>>3))>>(bit&7);
        unsigned z;
        if (k==3) {
            z = word&15;
            bit += 4;
        } else {
            unsigned run = table[640+(word&255)];
            if (run==8) run += table[640+((word>>8)&255)];
            z = (run<<k) | ((word>>(run+1))&((1u<<k)-1));
            bit += run+1+k;
        }
        if (z>14 || bit>1040) return 0;
        dst[j>>1] |= (uint8_t)(table[896+z]<<((j&1)*4));
    }
    return bit;
}
