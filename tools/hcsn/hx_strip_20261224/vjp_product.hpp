// Native HIA handles finite binary32 products in the reverse recurrence.
// This CPU test harness uses one worker. The counter records scalar ABI calls.
#include <cstdint>
#include <cstring>
#include <limits>
#include <cmath>

static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
extern "C" uint64_t mul_f32(uint64_t, uint64_t);
static thread_local uint64_t calls = 0;
extern "C" uint64_t call_count() { return calls; }

static inline float rev(float a, float b) {
    if (!(std::isfinite(a) && std::isfinite(b)))
        return std::numeric_limits<float>::quiet_NaN();
    uint32_t x, y;
    std::memcpy(&x, &a, 4);
    std::memcpy(&y, &b, 4);
    ++calls;
    const auto z = static_cast<uint32_t>(mul_f32(x, y));
    float ans;
    std::memcpy(&ans, &z, 4);
    return ans;
}

extern "C" void pairs(const float *a, const float *b, float *out, int n) {
    for (int i=0; i<n; ++i) out[i] = rev(a[i],b[i]);
}
