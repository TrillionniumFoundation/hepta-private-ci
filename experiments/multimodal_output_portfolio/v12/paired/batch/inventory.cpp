// Exact four-dimensional inventory DP for 2..32 jobs. Work backwards so
// equal-cost plans select the lexicographically smallest mask sequence.
#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <vector>

using Byte = std::uint8_t;

extern "C" int allocate(int batches, int jobs, const int* quota, const double* costs,
                        const Byte* forced, Byte* result) {
    if (batches <= 0 || jobs < 2 || jobs > 32) return 1;
    int cells = 1, target = 0;
    int stride[4];
    for (int k=0; k<4; ++k) {
        if (quota[k] < 0 || quota[k] > jobs) return 1;
        stride[k] = cells;
        cells *= quota[k]+1;
        target += quota[k];
    }
    if (target < jobs || target > 3*jobs) return 1;

    struct State { int index, possible, mandatory; };
    std::vector<std::vector<State>> layer(jobs+1);
    for (int t=1; t<=jobs; ++t) {
        // t denotes the length of the suffix. Its consumption and the
        // residual prefix must each satisfy all coordinate and total caps.
        for (int idx=0; idx<cells; ++idx) {
            int sum = 0, valid = 1, possible = 0, mandatory = 0;
            for (int k=0; k<4; ++k) {
                int q = (idx / stride[k]) % (quota[k]+1);
                valid &= q <= t && quota[k]-q <= jobs-t;
                sum += q;
                possible |= (q > 0) << k;
                mandatory |= (q == t) << k;
            }
            if (valid && sum >= t && sum <= 3*t &&
                target-sum >= jobs-t && target-sum <= 3*(jobs-t)) {
                layer[t].push_back({idx, possible, mandatory});
            }
        }
    }
    int offsets[16]{};
    for (int m=1; m<15; ++m) {
        for (int k=0; k<4; ++k) offsets[m] += ((m>>k)&1)*stride[k];
    }

    constexpr double inf = std::numeric_limits<double>::infinity();
    std::vector<double> prev(cells, inf), curr(cells, inf);
    std::vector<Byte> path(jobs*cells);
    // Cache allowed actions for every (positive, compulsory) coordinate set.
    std::array<std::vector<int>, 256> menu;
    for (int s=0; s<256; ++s) {
        for (int m=1; m<15; ++m) {
            if ((m & (s>>4)) == m && (m & (s&15)) == (s&15)) menu[s].push_back(m);
        }
    }
    for (int b=0; b<batches; ++b) {
        prev[0] = 0;
        for (int t=1; t<=jobs; ++t) {
            const int pos = jobs-t;
            const int must = forced[b*jobs+pos];
            if (must > 14) return 2;
            const double* cost = costs + 16*(b*jobs+pos);
            for (const auto& state: layer[t]) {
                double best = inf;
                Byte pick = 0;
                const int key = (state.possible<<4) | state.mandatory | must;
                for (int m : menu[key]) {
                    const double v = prev[state.index-offsets[m]] + cost[m];
                    if (v < best) {
                        best = v;
                        pick = Byte(m);
                    }
                }
                curr[state.index] = best;
                path[pos*cells+state.index] = pick;
            }
            if (t == 1) prev[0] = inf;
            else for (const auto& state: layer[t-1]) prev[state.index] = inf;
            curr.swap(prev);
        }
        int idx = cells-1;
        for (int i=0; i<jobs; ++i) {
            Byte m = path[i*cells+idx];
            if (!m) return 3;
            result[b*jobs+i] = m;
            idx -= offsets[m];
        }
        if (idx) return 4;
        prev[cells-1] = inf;
    }
    return 0;
}
