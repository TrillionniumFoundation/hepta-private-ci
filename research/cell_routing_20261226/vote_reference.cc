// Identical packet and preflight to vote.hepta. The input and output are disjoint.
#include <cstdint>
#include <cstddef>
#include <cstring>

namespace {
constexpr std::int64_t bound = 8 << 24;
std::uint32_t read_word(const std::uint8_t* p) {
    std::uint32_t word;
    std::memcpy(&word, p, 4);
    return word;  // x86-64 little-endian
}
}

extern "C" std::uint64_t vote_reference(const std::uint8_t *input, std::size_t size,
                                        std::uint8_t *out, std::size_t capacity,
                                        std::uint8_t *, std::size_t) {
    if (size < 4) return 1;
    const unsigned m = input[0], width = input[1], count = input[2], early = input[3];
    const unsigned header = 4+260*m;
    if (!m || m > 81 || width < 2 || width > 5 || !count || early > 1 ||
        size != header+count*width*64 || capacity < count*2) return 1;
    for (unsigned a=4; a<header; a+=4)
        if (read_word(input+a) > 2*bound) return 1;
    for (unsigned a=header; a<size; ++a)
        if (input[a] > 1) return 1;
    for (unsigned i=0; i<count; ++i) {
        const auto *order = input+header+i*width*64;
        unsigned votes[5] = {};
        for (unsigned j=0; j<m; ++j) {
            const auto *model = input+4+j*260;
            std::int64_t top = -66*bound;
            unsigned pick = 0;
            for (unsigned k=0; k<width; ++k) {
                std::int64_t value = read_word(model+256)-bound;
                for (unsigned t=0; t<64; ++t) {
                    if (order[k*64+t]) value += read_word(model+4*t)-bound;
                }
                if (value > top) {
                    top = value;
                    pick = k;
                }
            }
            ++votes[pick];
            if (!early && j+1 < m) continue;
            unsigned lead=0, first=0, second=0;
            for (unsigned k=0; k<width; ++k) {
                unsigned result = 8*votes[k]+width-k;
                if (result > first) {
                    second = first;
                    first = result;
                    lead = k;
                } else if (result > second) {
                    second = result;
                }
            }
            if (first > second+8*(m-j-1)) {
                out[2*i] = lead;
                out[2*i+1] = j+1;
                break;
            }
        }
    }
    return 0;
}
