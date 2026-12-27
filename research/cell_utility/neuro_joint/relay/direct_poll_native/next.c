#include <stddef.h>
#include <stdint.h>

typedef uint64_t (*kernel_t)(const uint8_t *, size_t, uint8_t *, size_t);

uint64_t choose(const uint8_t *restrict x, size_t n, uint8_t *restrict y, size_t m) {
    if (m > 4096 || n != 9 * m) return 100;
    for (size_t j = 0; j < m; j++) {
        const uint8_t *t = x + 9 * j;
        if (t[1] > t[0] || t[4] > t[3] || t[7] > t[6] ||
            t[0]+t[2]+t[3]+t[5]+t[6]+t[8] > 68) return 101;
    }
    for (size_t j = 0; j < m; j++) {
        const uint8_t *t = x + 9 * j;
        uint32_t d0 = 1u+t[0]+t[2], d1 = 1u+t[3]+t[5], d2 = 1u+t[6]+t[8];
        uint32_t l0 = 72u+132u*t[1], l1 = 68u+132u*t[4], l2 = 75u+132u*t[7];
        uint32_t u0 = l0+132u*t[2], u1 = l1+132u*t[5], u2 = l2+132u*t[8];
        if (l0*d1 >= u1*d0 && l0*d2 >= u2*d0)
            y[j] = 0;
        else if (l1*d0 > u0*d1 && l1*d2 >= u2*d1)
            y[j] = 1;
        else if (l2*d0 > u0*d2 && l2*d1 > u1*d2)
            y[j] = 2;
        else if (t[2] && (!t[5] || u0*d1 >= u1*d0) && (!t[8] || u0*d2 >= u2*d0))
            y[j] = 3;
        else if (t[5] && (!t[2] || u1*d0 > u0*d1) && (!t[8] || u1*d2 >= u2*d1))
            y[j] = 4;
        else
            y[j] = 5;
    }
    return 0;
}

/* Cost of the call mechanism with a single status result, no row processing. */
uint64_t empty(const uint8_t *x, size_t n, uint8_t *y, size_t m) {
    return (!x || !y || n != 9*m);
}

uint64_t drive(kernel_t fn, const uint8_t *x, size_t n, uint8_t *y, size_t m,
               size_t chunk, size_t repeat) {
    if (!fn || !chunk || chunk > 4096 || !repeat || n != 9*m) return 102;
    for (size_t r = 0; r < repeat; r++) {
        for (size_t j = 0; j < m; j += chunk) {
            size_t count = m-j < chunk ? m-j : chunk;
            uint64_t status = fn(x+9*j,9*count,y+j,count);
            if (status) return status;
        }
    }
    return 0;
}
