#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

using idx = std::int64_t;
constexpr double w = .012, span = .010, a0 = .011, log2c = .693147180559945309417232121458;

// Absolute price is B*=B0+s*R* plus s*L*z. q is the log coordinate of that same price.
struct Params {
    double b, center, L, lo, y0, half, edge;
    explicit Params(const double *x)
        : b(x[0]), center(x[1]), L(x[2]), lo(x[3]), y0(x[4]), half(x[5]), edge(x[6]) {}
};

struct Point {
    double z, dz, q, dq;
};

static inline Point price(double d, const Params &p, int mode) {
    const double t = std::tanh(d);
    const double a = a0 + span * t;
    Point r{t, 1 - t * t, t, 1 - t * t};
    if (mode == 2)
        return r;
    if (a < p.edge) {
        const double y = 2 * a / (1 + std::sqrt(1 - 2 * p.b * a / w));
        const double v = .5 * y * y / w;
        r.z = (v - p.center) / p.L;
        r.dz = (1 - p.b) * y / (w - p.b * y) * (1 - t * t);
        if (mode == 1) {
            const double pair = y + p.y0;
            const double lt = d > -5 ? std::log1p(t) : log2c + 2 * d - std::log1p(std::exp(2 * d));
            r.q =
                p.half * (lt + std::log((span / (p.center - p.lo)) * pair / (2 * w - p.b * pair)));
            r.dq = p.half * (1 - t) * y * (2 * w - p.b * pair) / ((w - p.b * y) * pair);
        } else {
            r.q = r.z;
            r.dq = r.dz;
        }
    } else if (mode == 1) {
        if (d >= 0) {
            r.q = d < 5 ? -std::log1p(-t) : 2 * d - log2c + std::log1p(std::exp(-2 * d));
            r.dq = 1 + t;
        } else {
            r.q = p.half * std::log1p(t / p.half);
            r.dq = p.half * r.dz / (p.half + t);
        }
    }
    return r;
}

static inline double unprice(double q, const Params &p, double &z) {
    if (q >= 0) {
        z = -std::expm1(-q);
        return .5 * (q + std::log1p(z));
    }
    const double s = q / p.half;
    z = p.half * std::expm1(s);
    const double r = p.lo + (p.center - p.lo) * std::exp(s);
    if (r >= w / 2)
        return std::atanh(z);
    const double y = std::sqrt(2 * w * r);
    const double t = s + std::log((p.center - p.lo) / span * (2 * w / (y + p.y0) - p.b));
    return .5 * (t - std::log(2 - std::exp(t)));
}

struct Features {
    double c, p, dc, dp;
};
static inline Features features(const double *table, double z, int simple) {
    if (simple) {
        const double *at = table + 32 * 4;
        return {at[2] * z, at[3] * z, at[2], at[3]};
    }
    double x = 32 + 64 * z;
    int k = std::clamp(static_cast<int>(x), 0, 95);
    double u = x - k;
    const double *b = table + 4 * k;
    double v[2], g[2];
    for (int j = 0; j < 2; ++j) {
        const double y = b[j], diff = b[4 + j] - y, s = b[2 + j] / 64, t = b[6 + j] / 64;
        const double two = 3 * diff - 2 * s - t, three = -2 * diff + s + t;
        v[j] = y + u * (s + u * (two + u * three));
        g[j] = 64 * (s + u * (2 * two + 3 * u * three));
    }
    return {v[0], v[1], g[0], g[1]};
}

static inline bool layout(idx n, idx t, idx m) {
    constexpr idx cap = std::numeric_limits<idx>::max() / (6 * sizeof(double));
    return n > 0 && t > 0 && m > 0 && n <= cap / t / m;
}

// State planes are previous net feedback and previous filtered equity. op=3 decodes log prices.
extern "C" int boundary_forward(idx n, idx t, idx m, int op, int simple, const double *coeff,
                                const double *table, const double *rates, const double *drive,
                                double *state, double *out, double *tape) {
    if (!layout(n, t, m) || op < 0 || op > 3 || (op == 2 && !simple) || !drive || !out || !table ||
        !state || !coeff || !rates || (op == 3 && tape))
        return -1;
    Params p(coeff);
    double gain = rates[0], cost = rates[1], leak = rates[2];
    if (!std::isfinite(gain) || !std::isfinite(cost) || !(leak >= 0 && leak < 1))
        return -2;
    for (idx i = 0; i < n; ++i) {
        for (idx j = 0; j < t; ++j) {
            for (idx k = 0; k < m; ++k) {
                const idx id = i * m + k, a = (i * t + j) * m + k;
                double old = state[id + n * m], h = state[id];
                if (!std::isfinite(drive[a]) || !std::isfinite(h) || !std::isfinite(old))
                    return -3;
                Point pt{};
                if (op == 3) {
                    out[a] = unprice(drive[a], p, pt.z) - h;
                } else {
                    pt = price(drive[a] + h, p, op);
                    out[a] = pt.q;
                }
                if (!std::isfinite(out[a]) || !(pt.z >= (op == 2 ? -1. : -.5) && pt.z <= 1))
                    return -4;
                auto f = features(table, pt.z, simple);
                const double s = leak * old + (1 - leak) * f.c;
                state[id + n * m] = s;
                state[id] = gain * f.p - cost * s;
                if (!std::isfinite(state[id]) || !std::isfinite(s))
                    return -5;
                if (tape) {
                    double *a0 = tape + 6 * a;
                    a0[0] = pt.dq;
                    a0[1] = f.dc * pt.dz;
                    a0[2] = f.dp * pt.dz;
                    a0[3] = f.p;
                    a0[4] = s;
                    a0[5] = old - f.c;
                }
            }
        }
    }
    return 0;
}

extern "C" int boundary_reverse(idx n, idx t, idx m, const double *rates, const double *tape,
                                const double *gy, double *state, double *dx, double *dr) {
    if (!layout(n, t, m) || !rates || !tape || !gy || !state || !dx || !dr)
        return -1;
    const double g = rates[0], k = rates[1], r = rates[2];
    double dg = 0, dk = 0, drho = 0;
    for (idx i = 0; i < n; ++i) {
        for (idx j = t - 1; j >= 0; --j) {
            for (idx c = 0; c < m; ++c) {
                const idx id = i * m + c, a = (i * t + j) * m + c;
                const double *v = tape + 6 * a;
                double dh = state[id];
                double ds = state[id + n * m] - k * dh;
                dg += dh * v[3];
                dk -= dh * v[4];
                drho += ds * v[5];
                double delta = gy[a] * v[0] + (1 - r) * ds * v[1] + g * dh * v[2];
                dx[a] = delta;
                state[id] = delta;
                state[id + n * m] = r * ds;
            }
        }
    }
    dr[0] = dg;
    dr[1] = dk;
    dr[2] = drho;
    return 0;
}
