// Same row format and preflight as sparse_counts.hepta. Inputs must not alias.
#include <cstdint>
#include <cstring>
#include <cstddef>

extern "C" std::uint64_t reference(const std::uint8_t *in, std::size_t n,
                                   std::uint8_t *out, std::size_t capacity,
                                   std::uint8_t *, std::size_t) {
    if (n < 3 || n > 540673 || in[0] < 1 || in[0] > 16) return 1;
    const unsigned limit = 65 + in[0];
    const unsigned need = 130 * limit;
    if (capacity < need) return 1;
    unsigned next = 0, rows = 0;
    for (std::size_t j = 1; j < n; ++j) {
        unsigned k = in[j];
        if (k < 65) {
            if (k < next || j+1 == n) return 1;
            next = k+1;
        } else {
            if (k >= limit || next != 65 || ++rows > 8192) return 1;
            next = 0;
        }
    }
    std::memset(out, 0, need);
    std::size_t first = 1;
    for (std::size_t j = 1; j < n; ++j) {
        auto *row = out + 130*in[j];
        for (auto t = first; in[t] <= 64; ++t) {
            auto *p = row + 2*in[t];
            if (++p[0] == 0) ++p[1];
        }
        if (in[j] > 64) first = j+1;
    }
    return 0;
}
