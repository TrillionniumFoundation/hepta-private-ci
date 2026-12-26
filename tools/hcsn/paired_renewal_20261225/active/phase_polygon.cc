// Produces candidate support numbers only. The certificate checker is independent.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

struct Action {
    int a, b;
    double u, v, c;

    double value(const std::vector<double> &h) const {
        return c + u * h[a] + v * h[b];
    }
};

int main(int argc, char **argv) {
    if (argc != 5) throw std::runtime_error("arguments: n radius low_milli high_milli");
    const int n = std::stoi(argv[1]), r = std::stoi(argv[2]), k = 4 * r;
    const std::array<double, 2> ends = {
        std::stoi(argv[3]) / 1000., std::stoi(argv[4]) / 1000.};
    if (n < 4 || n > 384 || r < 1 || r > 12 || ends[0] > ends[1] ||
        ends[0] <= -1 || ends[1] >= 1) throw std::runtime_error("bounds");
    const int size = n * n * k;
    std::vector<double> x(k), y(k), co(n * 3), h(size), next(size);
    std::vector<Action> policy(size);
    for (int t = 0; t < k; ++t) {
        x[t] = std::clamp(2 * r - t, -r, r);
        y[t] = std::min({r, t, k - t});
    }
    for (int j = 0; j < 3 * n; ++j) co[j] = std::cos((2 * std::acos(-1.) / n) * (j % n));
    for (int i = 0; i < size; ++i) h[i] = std::abs(x[i % k]) + std::abs(y[i % k]);
    for (int step = 0; step < 22; ++step) {
        std::fill(next.begin(), next.end(), -1.);
        for (int v = 0; v < n; ++v) for (int a = 0; a < n; ++a) {
            const int offset = (v * n + a) * k;
            for (int b = 0; b < n; ++b) {
                const int past = (a * n + b) * k;
                double j = co[v + a], f = co[v + a + b], s = co[v] + j + f;
                double l = co[a] - j + co[a + b] - f, m = co[a + b] - f;
                for (double rho : ends) {
                    double inv = 1. / (3. + rho * s), scale = rho * inv;
                    for (int t = 0; t < k; ++t) {
                        double u = x[t] * scale * l + y[t], w = x[t] * scale * m;
                        double p = std::abs(u), q = std::abs(w);
                        if (w < 0) u = -u;
                        double pos = (p == 0 && q == 0) ? 0 :
                            p > q ? (u >= 0 ? r*q/p : k-r*q/p) : 2*r-r*u/q;
                        int g = std::clamp(int(pos), 0, k - 1), d = (g + 1) % k;
                        Action cur{past + g, past + d, std::abs(u*y[d]-q*x[d])/r,
                                   std::abs(u*y[g]-q*x[g])/r,
                                   (std::abs(x[t])+.25*std::abs(y[t]))*3*inv};
                        const double value = cur.value(h);
                        if (value > next[offset + t]) {
                            next[offset + t] = value;
                            policy[offset + t] = cur;
                        }
                    }
                }
            }
        }
        double drift = 0;
        for (int i = 0; i < size; ++i) drift = std::max(drift, std::abs(next[i] - h[i]));
        std::cerr << step << ' ' << drift << ' '
                  << *std::max_element(next.begin(), next.end()) / r << '\n';
        if (!std::isfinite(drift) || drift > 1e5) throw std::runtime_error("diverged");
        h.swap(next);
        if (drift < .00005) break;
        for (int it = 0; it < 24; ++it) {
            for (int i = 0; i < size; ++i) next[i] = policy[i].value(h);
            h.swap(next);
        }
    }
    if (!std::cout.write(reinterpret_cast<const char *>(h.data()), size * sizeof(double)))
        throw std::runtime_error("write");
}
