/* IEEE binary64 for a bounded HIA subset. All arguments are bit patterns. */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <float.h>
#include <fenv.h>
#include <xmmintrin.h>

#if !defined(__x86_64__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__ || defined(__FAST_MATH__)
#error "Only strict little endian x86-64 in this experimental backend"
#endif
_Static_assert(DBL_MANT_DIG == 53 && DBL_MAX_EXP == 1024 && DBL_MIN_EXP == -1021, "binary64");
_Static_assert(sizeof(double) == 8 && FLT_EVAL_METHOD == 0, "no excess precision");

typedef struct { const uint8_t *p; uint64_t n; } Read;
typedef struct { uint8_t *p; uint64_t n; } Write;

static inline uint64_t bits(double x) {
    uint64_t answer;
    memcpy(&answer, &x, sizeof answer);
    return answer;
}
static inline double real(uint64_t x) {
    double answer;
    memcpy(&answer, &x, sizeof answer);
    return answer;
}
static inline uint64_t h_fp64_mul(uint64_t a, uint64_t b) { return bits(real(a)*real(b)); }
static inline uint64_t h_fp64_div(uint64_t a, uint64_t b) { return bits(real(a)/real(b)); }
static inline uint64_t h_signed_sum(uint64_t a, uint64_t b) { return bits(real(a)+real(b)); }

static inline uint64_t h_fp64_read(Read src, uint64_t offset) {
    if (offset > src.n || src.n - offset < 8) __builtin_trap();
    uint64_t v;
    memcpy(&v,src.p+offset,sizeof v);
    return v;
}
static inline uint64_t h_fp64_put(Write dst, uint64_t offset, uint64_t value) {
    if (offset > dst.n || dst.n - offset < 8) __builtin_trap();
    memcpy(dst.p+offset,&value,sizeof value);
    return 0;
}

static inline uint8_t byte_at(Write b, uint64_t index) {
    if (index >= b.n) __builtin_trap();
    return b.p[index];
}
static inline uint64_t shift_left(uint64_t a, uint64_t n) {
    if (n >= 64) __builtin_trap();
    return a << n;
}
static inline uint64_t shift_right(uint64_t a, uint64_t n) {
    if (n >= 64) __builtin_trap();
    return a >> n;
}

static inline int strict_binary64(void) {
    /* RN-even, masked arithmetic exceptions, no FTZ or DAZ. */
    return fegetround() == FE_TONEAREST && (_mm_getcsr() & 0xffc0u) == 0x1f80u;
}
