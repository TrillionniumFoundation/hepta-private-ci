// Narrow CPU primitive. The Python binding checks array types, sizes and disjoint outputs.
#include <cstddef>
#include <cstdint>

namespace {
constexpr std::size_t planes = 16;
constexpr std::size_t bytes = 12;
constexpr std::size_t width = 16;
constexpr std::size_t cells = 65536;
}

extern "C" int project(std::size_t n, const std::uint8_t *packed, const std::uint8_t *map,
                       std::uint16_t *codes) {
    if (n == 0 || n > 10000000 || !packed || !map || !codes) return 1;
    alignas(32) std::uint16_t table[bytes][256][planes] = {};
    for (std::size_t j = 0; j < planes; ++j) {
        for (std::size_t k = 0; k < width; ++k) {
            const unsigned b = map[j*width+k];
            if (b >= bytes*8) return 2;
            for (unsigned v = 0; v < 256; ++v) {
                table[b/8][v][j] |= ((v >> (b%8)) & 1u) << k;
            }
        }
    }
    for (std::size_t i = 0; i < n; ++i) {
        std::uint16_t result[planes] = {};
        for (std::size_t j = 0; j < bytes; ++j) {
            const auto &part = table[j][packed[bytes*i+j]];
            for (std::size_t k = 0; k < planes; ++k) result[k] |= part[k];
        }
        for (std::size_t k = 0; k < planes; ++k) codes[planes*i+k] = result[k];
    }
    return 0;
}

extern "C" int accumulate(std::size_t n, const std::uint16_t *codes, const std::uint8_t *flag,
                          std::int64_t *stats) {
    if (n == 0 || n > 10000000 || !codes || !flag || !stats) return 1;
    for (std::size_t i = 0; i < n; ++i) {
        if (flag[i] == 2) continue;
        if (flag[i] > 1) return 2;
        for (std::size_t k = 0; k < planes; ++k)
            ++stats[(k*cells+codes[planes*i+k])*2+flag[i]];
    }
    return 0;
}

extern "C" int gather(std::size_t n, const std::uint16_t *codes, const std::int64_t *w,
                      std::int64_t *score) {
    if (n == 0 || n > 10000000 || !codes || !w || !score) return 1;
    for (std::size_t i = 0; i < n; ++i) {
        std::int64_t z = 0;
        for (std::size_t k = 0; k < planes; ++k) {
            auto v = w[k*cells+codes[planes*i+k]];
            if (v < -(std::int64_t(1)<<52) || v > (std::int64_t(1)<<52)) return 2;
            z += v;
        }
        score[i] = z;
    }
    return 0;
}
