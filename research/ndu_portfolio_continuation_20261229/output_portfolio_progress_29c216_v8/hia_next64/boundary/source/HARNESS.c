#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
extern uint64_t next64(uint64_t, uint64_t);
int main(void) {
    unsigned count;
    if (scanf("%u", &count) != 1 || count != 32) return 2;
    for (unsigned i = 0; i < count; ++i) {
        unsigned id; uint64_t bits, direction;
        if (scanf("%u %" SCNx64 " %" SCNx64, &id, &bits, &direction) != 3 || id != i) return 3;
        uint64_t result = next64(bits, direction);
        if (printf("%u %016" PRIx64 " %016" PRIx64 " %016" PRIx64 "\n", i, bits, direction, result) < 0) return 4;
    }
    int c;
    do { c = getchar(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t');
    if (c != EOF || ferror(stdin) || fflush(stdout) != 0) return 5;
    return 0;
}
