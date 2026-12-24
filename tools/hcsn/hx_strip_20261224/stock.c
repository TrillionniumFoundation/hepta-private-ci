#include <stddef.h>
#include <stdint.h>

extern uint64_t stock_q30(uint64_t, uint64_t, uint64_t);

/* Separate validation at the array boundary. A malformed buffer is rejected before
   calling the scalar HIA operation, whose own public entry also checks its inputs. */
int sum_stock(size_t n, size_t k, const uint64_t *w, const uint64_t *old,
              const uint64_t *now, uint64_t *active, uint64_t *arrived) {
    const uint64_t unit = 1ull << 30;
    if (k == 0 || k > 65536 || n > SIZE_MAX/k) return 1;
    for (size_t i = 0; i < n; ++i) {
        uint64_t a = 0, j = 0;
        for (size_t b = 0; b < k; ++b) {
            const size_t r = i*k + b;
            if (w[r] > unit || old[r] > unit || now[r] > old[r]) return 2;
            uint64_t pair = stock_q30(w[r], old[r], now[r]);
            a += pair >> 32;
            j += pair & UINT32_MAX;
        }
        if (a + j > unit) return 3;
        active[i] = a;
        arrived[i] = j;
    }
    return 0;
}
