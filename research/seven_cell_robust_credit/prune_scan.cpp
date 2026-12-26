// Stream the HIA outputs in canonical order. No model or observations are used.
#include <algorithm>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

using I = std::int64_t;
extern "C" std::uint64_t prune_robust(std::uint64_t, std::uint64_t);

int main() {
    static_assert(std::endian::native == std::endian::little);
    constexpr I grid = 1 << 24;
    constexpr I mass = 32;
    std::uint32_t block[1025];
    for (I q = 2048; q <= 65536; q *= 2) {
        for (I parent : {0, 1}) {
            I count = 0, reversed = 0, equal = 0, weight = 0, worst = 0;
            for (I n00 = 0; n00 <= mass; ++n00) {
                for (I n01 = 0; n01 + n00 <= mass; ++n01) {
                    for (I n10 = 0; n10 + n01 + n00 <= mass; ++n10) {
                        const I n11 = mass - n00 - n01 - n10;
                        const I purchases = n10 + n11;
                        const I slope = n11 - parent * purchases;
                        const I all_slope = n01 + n11 - parent * mass;
                        const auto at = [&](I h) {
                            return grid * (q * purchases + slope * h) / (q * mass + all_slope * h);
                        };
                        for (I s = 0; s <= 1024; ++s) {
                            const I a = at(-64 - s);
                            const I b = at(-64 + s);
                            const auto reply = prune_robust(a, b);
                            if (reply > grid) return 1;
                            const I p = static_cast<I>(reply);
                            const I l = std::min(a,b), u = std::max(a,b);
                            if (p != l + 15 * (u-l) / 32) return 2;
                            const I diff = std::max(960 * (u-p), 1088 * (p-l)) - 510 * (u-l);
                            if (diff < 0 || diff >= 960) return 3;
                            ++count;
                            reversed += a > b;
                            equal += a == b;
                            weight += p;
                            worst = std::max(worst,diff);
                            block[s] = static_cast<std::uint32_t>(p);
                        }
                        if (std::fwrite(block, sizeof block, 1, stdout) != 1) return 4;
                    }
                }
            }
            for (I x : {q,parent,count,reversed,equal,weight,worst})
                std::fprintf(stderr,"%lld ",static_cast<long long>(x));
            std::fputc('\n',stderr);
        }
    }
    return std::fflush(stdout) ? 5 : 0;
}
