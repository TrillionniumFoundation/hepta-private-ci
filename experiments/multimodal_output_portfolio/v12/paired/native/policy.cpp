// C++17 CPU implementation of ../planner.py. Never takes labels or detail scores.
// The binding supplies finite, contiguous arrays and checks the fitted model.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>

namespace {
using Byte = std::uint8_t;
using Four = double[4];

struct Pair {
    int a, b, mask[4];
};

constexpr Pair pair(int u, int v) {
    Pair arm{u, v, {}};
    int n = 0;
    for (int m=1; m<15; ++m) {
        if ((m >> u & 1) && !(m >> v & 1)) {
            arm.mask[n++] = m;
        }
    }
    return arm;
}

constexpr Pair arms[] = {
    pair(0,1), pair(0,2), pair(0,3), pair(1,0), pair(1,2), pair(1,3),
    pair(2,0), pair(2,1), pair(2,3), pair(3,0), pair(3,1), pair(3,2)
};

double margin(const double* a) {
    const double ab = std::max(a[0], a[1]), cd = std::max(a[2], a[3]);
    const double second = std::max(std::min(ab, cd),
        std::max(std::min(a[0], a[1]), std::min(a[2], a[3])));
    return std::max(ab, cd) - second;
}

struct Risk {
    double base, step;
    double moment(const Four& p) const {
        const double zero = (1-p[0])*(1-p[1])*(1-p[2])*(1-p[3]);
        if (base == 0) {
            return .45*(1-zero) + .55*((p[0]+p[1]+p[2]+p[3])*.25);
        }
        const double mix = (1+step*p[0])*(1+step*p[1])*(1+step*p[2])*(1+step*p[3]);
        return base*mix - (base-1)*zero;
    }
};

template<bool Feedback, bool Balanced>
void solve(const double* model, const double* edges, const double* x, Risk risk,
           Byte* out, double* price) {
    // Rows are [coarse, fine, P[4], posterior[4]-fine] in channel-major order.
    const double* s[2][4];
    for (int j=0; j<2; ++j) {
        for (int k=0; k<4; ++k) {
            const double m = margin(x + 16*j + 4*k);
            int bin = 0;
            for (int i=0; i<15; ++i) {
                bin += m > edges[15*k+i];
            }
            s[j][k] = model + 10*(16*k+bin);
        }
    }
    double cost[16];
    Four shift[16][4];
    double best = std::numeric_limits<double>::infinity();
    int committed = 0;
    for (int m=1; m<15; ++m) {
        if constexpr (Balanced) {
            if (m!=3 && m!=5 && m!=6 && m!=9 && m!=10 && m!=12) {
                cost[m] = std::numeric_limits<double>::infinity();
                continue;
            }
        }
        Four e[2];
        for (int k=0; k<4; ++k) {
            const int take = (m >> k) & 1;
            e[0][k] = s[0][k][take];
            e[1][k] = s[1][k][1-take];
        }
        cost[m] = .5*(risk.moment(e[0])+risk.moment(e[1]));
        if (cost[m] < best) {
            best = cost[m];
            committed = m;
        }
        if constexpr (Feedback) {
            // Exactly one job owns each sensor for this mask. Compute its
            // conditional slope just once, then reuse it across all first pairs.
            for (int k=0; k<4; ++k) {
                const int j = 1-((m >> k) & 1);
                const double backup = e[j][k];
                e[j][k] = 1;
                const double high = risk.moment(e[j]);
                e[j][k] = 0;
                const double slope = .5*(high-risk.moment(e[j]));
                e[j][k] = backup;
                for (int z=0; z<4; ++z) {
                    shift[m][k][z] = slope*s[j][k][6+z];
                }
            }
        }
    }
    out[0] = Byte(committed);
    price[0] = best;
    if constexpr (!Feedback) return;

    double values[12];
    Byte tables[12][16];
    int canonical = 12;
    double minimum = std::numeric_limits<double>::infinity();
    for (int a=0; a<12; ++a) {
        const Pair& arm = arms[a];
        // Lay out the second observation contiguously for auto-vectorization.
        double v[4][4]{};
        int masks[4][4]{};
        int n = 0;
        for (int m : arm.mask) {
            if (m == committed) canonical = std::min(canonical, a);
            if constexpr (Balanced) {
                if (!std::isfinite(cost[m])) continue;
            }
            for (int z=0; z<4; ++z) {
                const double prefix = cost[m] + shift[m][arm.a][z];
                for (int w=0; w<4; ++w) {
                    const double c = prefix + shift[m][arm.b][w];
                    const bool take = !n || c < v[z][w];
                    v[z][w] = take ? c : v[z][w];
                    masks[z][w] = take ? m : masks[z][w];
                }
            }
            ++n;
        }
        // Ascending mask order preserves the reference argmin on exact ties.
        double value = 0;
        for (int z=0; z<4; ++z) {
            for (int w=0; w<4; ++w) {
                value += v[z][w] * s[0][arm.a][2+z] * s[1][arm.b][2+w];
                tables[a][4*z+w] = Byte(masks[z][w]);
            }
        }
        values[a] = value;
        minimum = std::min(minimum, value);
    }
    int start = 0;
    while (values[start] > minimum + 1e-12) ++start;
    price[1] = values[start];
    out[1] = Byte(start);
    out[2] = Byte(canonical);
    std::copy_n(tables[start], 16, out+3);
    std::copy_n(tables[canonical], 16, out+19);
}
} // namespace

extern "C" void plan_pairs(std::size_t n, const double* model, const double* edges,
                           const double* x, double base, double step, int feedback,
                           int balanced, Byte* out, double* price) {
    for (std::size_t i=0; i<n; ++i) {
        if (feedback) {
            if (balanced) solve<true,true>(model, edges, x, {base,step}, out, price);
            else solve<true,false>(model, edges, x, {base,step}, out, price);
        } else {
            if (balanced) solve<false,true>(model, edges, x, {base,step}, out, price);
            else solve<false,false>(model, edges, x, {base,step}, out, price);
        }
        x += 32;
        out += feedback ? 35 : 1;
        price += feedback ? 2 : 1;
    }
}
