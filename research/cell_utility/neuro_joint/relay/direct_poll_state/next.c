#include <stddef.h>
#include <stdint.h>

typedef uint64_t (*kernel_t)(const uint8_t *, size_t, uint8_t *, size_t);

uint64_t choose(const uint8_t *x, size_t n, uint8_t *y, size_t m) {
    if (n != 3 || m != 3) return 100;
    unsigned k = x[2];
    unsigned s = x[0]+((k&7)<<8), i = x[1]+((k&8)<<5);
    unsigned mode = k&16, tag = k>>5, horizon = mode ? 309 : 201;
    if (tag>2 || i>=horizon || s>4*i) return 101;
    unsigned strong = 15*s+30<19*(i+1);
    if (tag==1) s += 4;
    if (tag==0) s += strong;
    i++;
    unsigned action = tag==2 ? 2 : i==horizon ? 3 : 15*s+30<19*(i+1);
    y[0] = (uint8_t)s;
    y[1] = (uint8_t)i;
    y[2] = (uint8_t)((s>>8)+((i>>8)<<3)+mode+(action<<5));
    return 0;
}

uint64_t empty(const uint8_t *x, size_t n, uint8_t *y, size_t m) {
    return !x || !y || n != 3 || m != 3;
}

uint64_t drive(kernel_t fn, const uint8_t *x, size_t n, uint8_t *y, size_t m) {
    if (!fn || m != n || m%3) return 102;
    for (size_t j = 0; j < n; j += 3) {
        uint64_t status = fn(x+j,3,y+j,3);
        if (status) return status;
    }
    return 0;
}
