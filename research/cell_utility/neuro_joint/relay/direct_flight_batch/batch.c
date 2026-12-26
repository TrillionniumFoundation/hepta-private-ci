#include "../direct_flight_closed/share.c"

uint64_t batch(const uint8_t *restrict p, uint64_t n, uint8_t *restrict out, uint64_t size) {
    if (n % 16 || n/16 > 6305 || n/16*64 != size) return 100;
    for (size_t i = 0; i < n; i+=16) {
        uint64_t a, b;
        memcpy(&a,p+i,8);
        memcpy(&b,p+i+8,8);
        if (!a || (a & b) || (a | b) >= 256) return 101;
    }
    for (size_t i = 0; i < n; i+=16) {
        uint64_t a, b;
        memcpy(&a,p+i,8);
        memcpy(&b,p+i+8,8);
        uint64_t plus = 40320u/__builtin_popcount((unsigned)(a|b));
        uint64_t minus = b ? plus-40320u/__builtin_popcount((unsigned)b) : 0;
        for (size_t j = 0; j < 8; j++) {
            uint64_t flag = 1u << j;
            uint64_t x = (a & flag) ? plus : (b & flag) ? minus : 0;
            memcpy(out+4*i+8*j,&x,8);
        }
    }
    return 0;
}

/* One deployment and fixed buffers per timed call. */
uint64_t drive(fn action, const uint8_t *p, uint64_t n, uint8_t *out,
               uint64_t size, uint64_t bulk, uint64_t loops) {
    if (n % 16 || n/16 > 6305 || n/16*64 != size) return 100;
    for (uint64_t r = 0; r < loops; r++) {
        uint64_t rc = bulk ? action(p,n,out,size) : repeat_frames(action,p,n,out,size);
        if (rc) return rc;
    }
    return 0;
}
