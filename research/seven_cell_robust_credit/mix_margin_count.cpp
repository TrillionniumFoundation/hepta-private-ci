// Count equal mixtures by intersecting threshold sets in sorted order on a little endian host.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <numeric>
#include <vector>

using I = std::int32_t;
using W = std::uint64_t;
constexpr int COLS = 20;
constexpr int TILE = 1024;

int main() {
    I n;
    if (std::fread(&n, sizeof n, 1, stdin) != 1 || n <= 0 || n > 117649) return 2;
    const int words = (n + 63) / 64;
    std::vector<I> x(n*COLS), table(n*2);
    if (std::fread(x.data(), sizeof(I), x.size(), stdin) != x.size() || std::fgetc(stdin)!=EOF) return 3;
    std::vector<std::vector<I>> rank(COLS, std::vector<I>(n));
    for (int k = 0; k < COLS; ++k) {
        const auto* p = x.data()+n*k;
        std::iota(rank[k].begin(),rank[k].end(),0);
        std::sort(rank[k].begin(),rank[k].end(),[&](I a,I b){return p[a]>p[b];});
    }
    std::vector<W> valid(TILE*words), mask(words);
    for (int start = 0; start < n; start += TILE) {
        const int size = std::min(n-start,TILE);
        std::vector<I> local(size);
        std::iota(local.begin(),local.end(),0);
        std::fill(valid.begin(),valid.end(),~W(0));
        for (int k = 0; k < COLS; ++k) {
            auto* p = x.data()+n*k;
            std::sort(local.begin(),local.end(),[&](I a,I b){return p[start+a]<p[start+b];});
            std::fill(mask.begin(),mask.end(),0);
            int next = 0;
            for (I i : local) {
                while (next<n && std::int64_t(p[start+i])+p[rank[k][next]] >= 1-(k&1)) {
                    const auto j = rank[k][next++];
                    mask[j/64] |= W(1)<<(j%64);
                }
                auto* row = valid.data()+words*i;
                for (int w = start/64; w < words; ++w) row[w] &= mask[w];
            }
        }
        for (int i = 0; i < size; ++i) {
            const int j = start+i;
            W* row = valid.data()+words*i;
            row[j/64] &= ~W(0)<<(j%64);
            I count = 0, first = n;
            for (int w = j/64; w < words; ++w) {
                if (row[w] && first==n) first = 64*w+__builtin_ctzll(row[w]);
                count += __builtin_popcountll(row[w]);
            }
            table[j*2] = count;
            table[j*2+1] = first;
        }
    }
    if (std::fwrite(table.data(),sizeof(I),table.size(),stdout)!=table.size()) return 4;
    return 0;
}
