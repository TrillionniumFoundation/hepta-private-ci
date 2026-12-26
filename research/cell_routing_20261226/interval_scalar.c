/* Scalar control for comparing identical layouts, independent of the HIA build. */
#include <stdint.h>
#include <string.h>

#if !defined(__x86_64__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "Reference is qualified only for little endian Linux x86-64"
#endif

typedef uint64_t word;
typedef unsigned char byte;

enum { ceiling = 1073741824u, maximum = 4096u, unit = 16777216u };

static inline word read64(const byte *x) {
    word value;
    memcpy(&value, x, sizeof value);
    return value;
}

static inline void write64(byte *x, word value) {
    memcpy(x, &value, sizeof value);
}

#if defined(INTERSECTION)
word f0(const byte *restrict x, word n, byte *restrict out, word cap,
        byte *restrict scratch, word available) {
    if (n < 40) return 1;
    const word id = read64(x+8), width = read64(x+16);
    const word rows = read64(x+24), margin = read64(x+32);
    if (read64(x) != 826886728 || !id || !width || width > maximum ||
        rows > maximum || !margin || margin > unit || n != 40*(1+rows)) return 1;
    if (cap < 16*width || available < 16*width) return 4;
    for (word i = 0; i < width; ++i) {
        write64(scratch+16*i, 0);
        write64(scratch+16*i+8, ceiling);
    }
    for (word pos = 40; pos < n; pos += 40) {
        const word col = read64(x+pos+8), direction = read64(x+pos+16);
        const word a = read64(x+pos+24), b = read64(x+pos+32);
        if (read64(x+pos) != id || col >= width ||
            (direction != 1 && direction != 2) || a > UINT32_MAX || b > UINT32_MAX) return 2;
        byte *p = scratch+16*col;
        word low = read64(p), high = read64(p+8);
        if (direction == 1) {
            if (b+margin > a+low) low = b+margin-a;
        } else {
            if (b < a+margin) return 3;
            if (b-a-margin < high) high = b-a-margin;
        }
        if (low > high) return 3;
        write64(p, low);
        write64(p+8, high);
    }
    memcpy(out, scratch, 16*width);
    return 0;
}
#elif defined(SELECTION)
word f0(const byte *restrict x, word n, byte *restrict out, word cap,
        byte *restrict scratch, word available) {
    (void)scratch;
    (void)available;
    if (n < 24) return 1;
    const word width = read64(x+8), count = read64(x+16);
    if (read64(x) != 826493512 || !width || width > maximum || !count ||
        count > maximum || n != 24+16*(width+count)) return 1;
    if (cap < 16) return 4;
    for (word i = 0; i < width; ++i) {
        const word low = read64(x+24+16*i), high = read64(x+32+16*i);
        if (low > high || high > ceiling) return 2;
    }
    word index = 0, best = 0;
    for (word j = 0; j < count; ++j) {
        const byte *row = x+24+16*(width+j);
        const word a = read64(row), col = read64(row+8);
        if (a > UINT32_MAX || col > width) return 2;
        const word value = col ? a+read64(x+8+16*col) : a;
        if (value > best) {
            index = j;
            best = value;
        }
    }
    write64(out, index);
    write64(out+8, best);
    return 0;
}
#else
#error "Select a reference program"
#endif
