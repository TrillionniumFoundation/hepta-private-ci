#include <stdint.h>
#include <string.h>

static uint64_t load(const uint8_t *p) {
    uint64_t v;
    memcpy(&v,p,sizeof v);
    return v;
}

static void put(uint8_t *p, uint64_t value) {
    memcpy(p,&value,sizeof value);
}

static unsigned choose(uint64_t lengths) {
    unsigned best = 0;
    for (unsigned k=1; k<4; ++k)
        if ((uint16_t)(lengths>>(k*16))<(uint16_t)(lengths>>(best*16))) best=k;
    return best;
}

#define PROTOTYPE(name) uint32_t name(const uint8_t *table, uint64_t tl, \
    const uint8_t *meta, uint64_t ml, const uint8_t *data, uint64_t dl, \
    uint8_t *dst, uint64_t ol)

PROTOTYPE(pack_lex) {
    (void)meta;
    if (tl!=11152 || ml!=8 || dl!=128 || ol!=138) return 0;
    unsigned bit = 16;
    for (unsigned j=0; j<128; j+=16) {
        uint64_t widths = 0;
        for (unsigned i=j; i<j+16; ++i) {
            uint64_t value = load(table+912+8*data[i]);
            if (!value) return 0;
            widths += value;
        }
        unsigned k = choose(widths);
        put(dst,load(dst)|((uint64_t)k<<(j/8)));
        for (unsigned i=j; i<j+16; ++i) {
            uint64_t packed = load(table+2960+2048*k+8*data[i]);
            uint8_t *address = dst+(bit>>3);
            put(address,load(address)|((packed>>8)<<(bit&7)));
            bit += packed&255;
        }
    }
    return bit;
}

PROTOTYPE(unpack_lex) {
    (void)meta;
    if (tl!=11152 || ml!=8 || dl!=138 || ol!=128) return 0;
    unsigned bit = 16;
    uint64_t modes = load(data);
    uint64_t widths = 0;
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
        unsigned digit = table[896+z];
        widths += load(table+8*digit);
        dst[j>>1] |= (uint8_t)(digit<<((j&1)*4));
        if ((j&31)==31) {
            if (choose(widths)!=k) return 0;
            widths=0;
        }
    }
    return bit;
}
