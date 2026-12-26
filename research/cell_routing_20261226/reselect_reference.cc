#include <cstdint>

// Same 20 descending scans and exact score ordering as reselect.hepta.
extern "C" uint64_t reselect(const uint8_t* p, uint64_t n, uint8_t* dst, uint64_t cap,
                              uint8_t*, uint64_t) {
    if (n != 260 || cap < 20) return 1;
    auto word = [p](int i) -> uint64_t { return p[i] + (p[i+1] << 8); };
    if (word(0) <= word(2)) return 1;
    const auto left = word(0) - word(2);
    for (int i = 4; i < 260; i += 4) {
        const auto all = word(i), rem = word(i+2);
        if (all < rem || rem > word(2) || all-rem > left) return 1;
    }
    uint64_t ceiling = uint64_t{1} << 48;
    for (int j = 0; j < 20; ++j) {
        uint64_t high = 0;
        for (int i = 4; i < 260; i += 4) {
            const auto count = word(i) - word(i+2);
            const auto key = count*(left-count)*256 + (260-i);
            if (key < ceiling && key > high) high = key;
        }
        dst[j] = static_cast<uint8_t>(108 - (((high-1) & 255) >> 2));
        ceiling = high;
    }
    return 0;
}
