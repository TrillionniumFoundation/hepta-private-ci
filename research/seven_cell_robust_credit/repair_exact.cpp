// Exhaustive replay with one integer threshold per available rank. Read numeric cases only.
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <vector>

struct Example {
    std::array<int, 4> votes{};
    unsigned reference{};
};

int main() {
    int count;
    if (!(std::cin >> count) || count < 1 || count > 1000) return 1;
    std::vector<Example> examples(count);
    for (auto& e : examples) {
        for (auto& x : e.votes) {
            if (!(std::cin >> x) || x < -1 || x > 16) return 2;
        }
        if (!(std::cin >> e.reference) || e.reference > 15) return 3;
    }
    std::cin >> std::ws;
    if (!std::cin.eof()) return 4;
    std::array<int, 4> levels{};
    for (int code = 0; code < 18 * 18 * 18 * 18; ++code) {
        int id = code;
        for (int j = 3; j >= 0; --j) {
            levels[j] = id % 18;
            id /= 18;
        }
        int total = 0, hits = 0;
        for (const auto& e : examples) {
            unsigned out = 0;
            for (int k = 0; k < 4; ++k) {
                if (e.votes[k] >= levels[k]) out |= (1u << k);
            }
            const int size = std::popcount(out) + std::popcount(e.reference);
            total += size ? 20000 * std::popcount(out & e.reference) / size : 10000;
            hits += out == e.reference;
        }
        std::cout << total << ' ' << hits << '\n';
    }
    return !std::cout;
}
