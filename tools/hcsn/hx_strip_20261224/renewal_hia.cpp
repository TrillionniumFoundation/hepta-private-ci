// CPU driver. Both paths consume the same number of independent draws at each cell.
// The three fixed-point entry points are provided solely by the HIA object.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <random>

using u64 = std::uint64_t;
static constexpr u64 Q = 1ull << 30;
static constexpr u64 mask = (1ull << 32) - 1;
static constexpr u64 reject = (1ull << 63) - 1;
static constexpr double scale = 1. / Q;
static constexpr double B = 1237. / 3150., K = 185. / 81.;
static constexpr double W = 1.2 * (29. / 81. - 19. / 63.);
static constexpr double U = (5. / 3 * W + 6 * W) / 5, A = K / 4 - B - U;

extern "C" u64 renewal_price(u64, u64);
extern "C" u64 renewal_mean(u64, u64, u64);
extern "C" u64 renewal_fire(u64, u64, u64, u64, u64);

struct Law {
    double s, f;
};

static inline Law exact(double x) {
    if (x <= 0)
        return {27. / 64, 1. - .375 * std::exp(2 * x)};
    double z = std::exp(-x), z2 = z * z, z3 = z2 * z;
    double call = 1 + z * (-K / 4 + A * z2 + (U + W * x) * z3) / B;
    double put = (1 + 3 * x) * z3;
    return {(9 * call + 27 * put) / 64, (.625 + .5 * x) * z2};
}

extern "C" int prices(const double *u, const double *b, double *values, int count) {
    if (!u || !b || !values || count < 1 || count > 10000000)
        return 1;
    for (int i = 0; i < count; i++) {
        if (!(b[i] >= 0 && b[i] <= 1 && std::abs(u[i]) <= 24.))
            return 2;
        u64 p = renewal_price(u64(b[i] * Q + .5), u64((u[i] + 24.) * Q + .5));
        if (p == reject)
            return 3;
        values[i * 2] = double(p >> 32) * scale;
        values[i * 2 + 1] = double(p & mask) * scale;
    }
    return 0;
}

// State has two planes. In finite mode plane 1 is an integer count, not a proportion.
extern "C" int roll(const double *drive, double *out, std::uint32_t *events, double *state,
                    int lanes, int steps, int offset, int n, int hia, u64 seed) {
    if (!drive || !out || !events || !state || lanes <= 0 || steps <= 0 || offset < 0 ||
        int64_t(lanes) * steps > (1 << 27) || int64_t(offset) + steps > (1 << 25) || n < 0 ||
        n > 8192 || (hia != 0 && hia != 1))
        return 1;
    for (int t = 0; t < steps; t++) {
        std::mt19937_64 rng(seed + u64(t + offset));
        for (int i = 0; i < lanes; i++) {
            int j = t * lanes + i;
            const double b = state[i], a = state[i + lanes], u = drive[j];
            if (!(b >= 0 && b <= 1 && a >= 0 && (n ? a <= n && std::floor(a) == a : a <= 1) &&
                  std::isfinite(u)))
                return 2;
            const u64 bq = u64(b * Q + .5);
            u64 p = 0;
            Law law;
            if (hia) {
                p = renewal_price(bq, u64((std::clamp(u, -24., 24.) + 24.) * Q + .5));
                if (p == reject)
                    return 3;
                law = {double(p >> 32) * scale, double(p & mask) * scale};
            } else {
                law = exact(.825 - u - .35 * b);
            }
            int hits = 0, releases = 0;
            for (int k = 0; k < n; k++) {
                const double v = (rng() >> 11) * 0x1p-53;
                if (k < a)
                    hits += (v < law.f);
                else
                    releases += (v < .5);
            }
            events[j] = (std::uint32_t(hits) << 16) | std::uint32_t(releases);
            if (hia) {
                const u64 x = n ? renewal_fire(bq, u64(a), n, p, (u64(hits) << 32) | releases)
                                : renewal_mean(bq, u64(a * Q + .5), p);
                if (x == reject)
                    return 4;
                state[i] = double(x >> 32) * scale;
                state[i + lanes] = double(x & mask) * (n ? 1. : scale);
            } else {
                const double y = n ? double(hits) / n : a * law.f;
                state[i] = .25 * b + law.s + .1875 * y;
                state[i + lanes] = n ? a + releases - hits : .5 + .5 * a - y;
            }
            out[j] = 6 * (state[i] - .375);
        }
    }
    return 0;
}

// Isolate the price function and the common random sampler using recorded state inputs.

extern "C" int rate_control(const double *u, const double *b, double *values, int count) {
    if (!u || !b || !values || count < 1 || count > 10000000)
        return 1;
    for (int i = 0; i < count; i++) {
        if (!(b[i] >= 0 && b[i] <= 1 && std::abs(u[i]) <= 24.))
            return 2;
        auto law = exact(.825 - u[i] - .35 * b[i]);
        values[2 * i] = law.s;
        values[2 * i + 1] = law.f;
    }
    return 0;
}

extern "C" int draw_control(const double *values, std::uint32_t *events, int *ready, int lanes,
                            int steps, int n, u64 seed) {
    if (!values || !events || !ready || lanes <= 0 || steps <= 0 ||
        int64_t(lanes) * steps > (1 << 27) || n < 2 || n > 8192 || n % 2)
        return 1;
    std::fill_n(ready, lanes, n / 2);
    for (int t = 0; t < steps; t++) {
        std::mt19937_64 rng(seed + u64(t));
        for (int i = 0; i < lanes; i++) {
            int j = t * lanes + i;
            double f = values[2 * j + 1];
            if (!(f >= 0 && f <= 1))
                return 2;
            int a = ready[i], hits = 0, releases = 0;
            for (int k = 0; k < n; k++) {
                const double v = (rng() >> 11) * 0x1p-53;
                if (k < a)
                    hits += (v < f);
                else
                    releases += (v < .5);
            }
            events[j] = (std::uint32_t(hits) << 16) | std::uint32_t(releases);
            ready[i] = a + releases - hits;
        }
    }
    return 0;
}
