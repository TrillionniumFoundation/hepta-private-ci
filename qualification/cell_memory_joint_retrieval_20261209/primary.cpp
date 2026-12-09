#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <vector>

// All subset costs use 16 units per query. A packed value compares loss
// before attempted queries. Any disjoint union has at most 64 attempts.
constexpr int universe = 65535;
constexpr int radix = 65;
constexpr int infinity = 10000000;
using Mask = unsigned;
struct State {
    int score = -1;
    Mask first = 0;
};
class Solver {
    std::vector<int> block;
    std::vector<State> memo;
    std::array<Mask, 4> one_bits{};
    State& entry(Mask s, int k) { return memo[k * 65536 + s]; }
public:
    std::uint64_t states = 0, transitions = 0;
    Solver(int availability, int fee): block(65536), memo(9 * 65536) {
        for (unsigned x = 0; x < 16; ++x)
            for (int j = 0; j < 4; ++j)
                if (x & (1u << j)) one_bits[j] |= 1u << x;
        for (Mask s = 1; s <= universe; ++s) {
            const int n = __builtin_popcount(s);
            for (Mask ones : one_bits) {
                const int a = __builtin_popcount(s & ones);
                const int r = std::min(a, n - a);
                const int if_read = fee * n + (16 - availability) * r;
                const int if_guess = 16 * r;
                block[s] += if_read < if_guess ? if_read * radix + n : if_guess * radix;
            }
        }
    }
    int optimum(Mask s, int k) {
        if (k == 1) return block[s];
        State& state = entry(s, k);
        if (state.score >= 0) return state.score;
        ++states;
        const Mask anchor = s & -s;
        const Mask optional = s ^ anchor;
        state.score = infinity;
        for (Mask t = optional;; t = (t - 1) & optional) {
            const Mask first = t | anchor;
            const Mask rest = s ^ first;
            if (__builtin_popcount(rest) >= k - 1) {
                ++transitions;
                const int score = block[first] + optimum(rest, k - 1);
                if (score < state.score || (score == state.score && first < state.first))
                    state = {score, first};
            }
            if (!t) break;
        }
        return state.score;
    }
    void emit(int p, int c, int bits) {
        int k = 1 << bits;
        Mask s = universe;
        std::vector<Mask> masks;
        int score = 0;
        if (k == 16) {
            for (int x = 0; x < 16; ++x) masks.push_back(1u << x);
        } else {
            score = optimum(s, k);
            while (k > 1) {
                const Mask first = entry(s, k).first;
                masks.push_back(first);
                s ^= first;
                --k;
            }
            masks.push_back(s);
        }
        std::cout << p << ' ' << c << ' ' << bits << ' ' << score / radix
                  << ' ' << score % radix << ' ' << states << ' ' << transitions;
        for (Mask mask : masks) std::cout << ' ' << mask;
        std::cout << '\n';
    }
};
int main() {
    int p, c;
    while (std::cin >> p >> c) {
        if (p < 0 || p > 16 || c < 0 || c > 16) return 2;
        Solver solver(p, c);
        for (int b = 0; b <= 4; ++b) solver.emit(p, c, b);
    }
    return 0;
}
