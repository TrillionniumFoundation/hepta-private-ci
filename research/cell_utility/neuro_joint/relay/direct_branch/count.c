#include <stdint.h>
#include <string.h>

uint32_t count_events(const uint8_t *bits, uint64_t n,
                      const uint8_t *labels, uint64_t m,
                      uint8_t *out, uint64_t z) {
    if (!n || n>512 || n!=m || z!=8) return 0;
    uint64_t total = 0;
    for (uint64_t i=0; i<n; ++i) {
        if (bits[i]>1 || labels[i]>1) return 0;
        total += UINT64_C(1) << (16*(2*bits[i]+labels[i]));
    }
    memcpy(out,&total,sizeof total);
    return 8;
}
