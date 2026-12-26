// CPU kernel for the scalar ReLU coordinate subproblems on a validated binary design.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace {
struct Break {
    double root;
    double projection;
    double curvature;
};

double solve(std::vector<Break>& events, double center) {
    if (events.empty()) return center;
    std::sort(events.begin(), events.end(),
              [](const Break& a, const Break& b) { return a.root < b.root; });
    double alpha = 4.0, beta = 4.0*center, gamma = 0.0;
    double best = std::numeric_limits<double>::infinity(), result = center;
    double low = -std::numeric_limits<double>::infinity();
    auto check = [&](double high) {
        const double t = std::max(low, std::min(beta/alpha, high));
        const double value = t*(alpha*t-2*beta)+gamma;
        if (value < best) {
            best = value;
            result = t;
        }
    };
    for (const auto& e : events) {
        check(e.root);
        low = e.root;
        alpha += e.curvature;
        beta += e.curvature*e.root-e.projection;
        gamma += e.root*(e.curvature*e.root-2*e.projection);
    }
    check(std::numeric_limits<double>::infinity());
    return result;
}
}

extern "C" double scalar_min(int n, const double* r, const double* b,
                             const double* q, double center) {
    std::vector<Break> events;
    for (int i = 0; i < n; ++i) events.push_back({r[i], b[i], q[i]});
    return solve(events, center);
}

extern "C" int sweep(int rows, int d, int kmax, int c, const double* x,
                     const double* freq, const double* anchor, double* u,
                     const double* v, double* residual) {
    if (rows < 1 || rows > 65536 || d != 65 || kmax != 16 || c < 2 || c > 16)
        return 1;
    try {
        std::vector<std::vector<int>> columns(d), active(rows);
        std::vector<double> z(rows), projected(rows);
        std::vector<Break> events;
        events.reserve(rows);
        for (int i = 0; i < rows; ++i) {
            if (!(freq[i] > 0 && freq[i] <= 65536)) return 2;
            for (int j = 0; j < d; ++j) {
                const double a = x[i*d+j];
                if (a == 0) continue;
                if (a != 1) return 3;
                columns[j].push_back(i);
                active[i].push_back(j);
            }
        }
        for (int k = 0; k < kmax; ++k) {
            const double* head = v+k*c;
            double norm = 0;
            for (int h = 0; h < c; ++h) norm += head[h]*head[h];
            for (int i = 0; i < rows; ++i) {
                double dot = 0;
                for (int j : active[i]) dot += u[j*kmax+k];
                z[i] = dot;
                const double scale = freq[i]*std::max(0., dot);
                double s = 0;
                for (int h = 0; h < c; ++h) {
                    residual[i*c+h] -= scale*head[h];
                    s += residual[i*c+h]*head[h];
                }
                projected[i] = s;
            }
            for (int j = 0; j < d; ++j) {
                const int index = j*kmax+k;
                const double old = u[index];
                events.clear();
                if (norm > 0) {
                    for (int i : columns[j])
                        events.push_back({old-z[i], projected[i], norm*freq[i]});
                }
                const double value = solve(events, anchor[index]);
                if (!std::isfinite(value)) return 4;
                for (int i : columns[j]) z[i] += value-old;
                u[index] = value;
            }
            for (int i = 0; i < rows; ++i) {
                double scale = freq[i]*std::max(0., z[i]);
                for (int h = 0; h < c; ++h)
                    residual[i*c+h] += scale*head[h];
            }
        }
        return 0;
    } catch (...) {
        return 5;
    }
}
