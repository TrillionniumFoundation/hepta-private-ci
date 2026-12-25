// Short sections from the prescribed initial state, 1..8 frames only.
// Triangular tape in [batch,channel,frame-of-observation,frame-of-birth] order.
// A cohort born at i expires after frame i+7. Thus no expiry re-entry occurs here.
#include <cmath>
#include <cstdint>
using index_t = std::int64_t;
namespace {
constexpr int K = 8, W = 205;
struct Values {
    double s, h, su, hu, sx, hx;
};
struct Axis {
    int start;
    double b[3], d[3];
    Axis(double x, int rate, int base) {
        const double a = x * rate;
        int k = static_cast<int>(std::floor(a + .5));
        start = k - base - 1;
        const double t = a - k;
        b[0] = .5 * (.5 - t) * (.5 - t);
        b[1] = .75 - t * t;
        b[2] = .5 * (.5 + t) * (.5 + t);
        d[0] = rate * (t - .5);
        d[1] = -2 * rate * t;
        d[2] = rate * (t + .5);
    }
};
inline Values sample(const double *table, double u, double x) {
    const Axis a(u, 800, 38), p(x, 1000, 98);
    Values v{};
    for (int j = 0; j < 3; ++j) {
        const auto *row = table + 2 * ((a.start + j) * W + p.start);
        const double s = p.b[0] * row[0] + p.b[1] * row[2] + p.b[2] * row[4];
        const double h = p.b[0] * row[1] + p.b[1] * row[3] + p.b[2] * row[5];
        v.s += a.b[j] * s;
        v.h += a.b[j] * h;
        v.su += a.d[j] * s;
        v.hu += a.d[j] * h;
        v.sx += a.b[j] * (p.d[0] * row[0] + p.d[1] * row[2] + p.d[2] * row[4]);
        v.hx += a.b[j] * (p.d[0] * row[1] + p.d[1] * row[3] + p.d[2] * row[5]);
    }
    return v;
}
inline index_t offset(int t, int i) { return 3 * t + 3 * t * (t + 1) + 3 + 6 * i; }
inline index_t frame(int t) { return 3 * t + 3 * t * (t + 1); }
} // namespace
extern "C" int face_forward(index_t n, int steps, index_t channels, double growth, double r,
                            double center, const double *table, const double *input, double *output,
                            double *tape) {
    if (steps < 1 || steps > K || n < 1 || channels < 1 || !(r >= 0 && r <= 1))
        return 1;
    double retain[K] = {1};
    for (int i = 1; i < K; ++i)
        retain[i] = retain[i - 1] * r;
    for (index_t k = 0; k < n * channels; ++k) {
        const index_t pos = (k / channels) * steps * channels + (k % channels);
        double b = 0., x[K], a[K], u[K], hit[K], live[K];
        auto *tr = tape ? tape + k * frame(steps) : nullptr;
        for (int t = 0; t < steps; ++t) {
            const double d = input[pos + t * channels];
            if (!std::isfinite(d) || !std::isfinite(b) || std::abs(b) > 1.000001)
                return 2;
            const double z = std::tanh(d);
            x[t] = .2 - .085 * z - .015 * b;
            u[t] = 0.;
            a[t] = t == 0 ? 1. : 1 - r + (t >= 3 ? retain[3] * hit[t - 3] : 0.);
            live[t] = 1.;
            double alarm = 0., score = 0.;
            for (int i = 0; i <= t; ++i) {
                u[i] += .1 * (1 + .5 * b);
                const Values m = sample(table, u[i], x[i]);
                const double mass = a[i] * retain[t - i];
                const double fall = live[i] - m.s;
                score += mass * m.h;
                alarm += mass * fall;
                live[i] = m.s;
                if (tr) {
                    double *item = tr + offset(t, i);
                    item[0] = fall;
                    item[1] = m.h;
                    item[2] = m.su;
                    item[3] = m.hu;
                    item[4] = m.sx;
                    item[5] = m.hx;
                }
            }
            hit[t] = alarm;
            const double v = std::tanh(score - center);
            b = .35 * b + .65 * v;
            output[pos + t * channels] = .1 * growth * (1 + .5 * b);
            if (tr) {
                tr[frame(t)] = z;
                tr[frame(t) + 1] = v;
                tr[frame(t) + 2] = a[t];
            }
        }
    }
    return 0;
}
extern "C" void face_reverse(index_t n, int steps, index_t channels, double growth, double r,
                             const double *tape, const double *grad, double *result) {
    if (steps < 1 || steps > K || n < 1 || channels < 1)
        return;
    double retain[K] = {1};
    for (int i = 1; i < K; ++i)
        retain[i] = retain[i - 1] * r;
    for (index_t k = 0; k < n * channels; ++k) {
        const index_t pos = (k / channels) * steps * channels + (k % channels);
        const double *tr = tape + k * frame(steps);
        double dx[K] = {}, da[K] = {}, du[K] = {}, db = 0., next = 0.;
        for (int t = steps - 1; t >= 0; --t) {
            const double z = tr[frame(t)], v = tr[frame(t) + 1];
            db += .05 * growth * grad[pos + t * channels];
            const double dy = .65 * (1 - v * v) * db;
            const double dj = (t + 3 < steps) ? retain[3] * da[t + 3] : 0.;
            double clock = 0.;
            for (int i = 0; i <= t; ++i) {
                const double *v0 = tr + offset(t, i);
                const double w = retain[t - i];
                const double a = w * tr[frame(i) + 2];
                da[i] += w * (dj * v0[0] + dy * v0[1]);
                // Survival at t also enters the next hit increment, with one more retention.
                const double ds = a * (r * next - dj);
                dx[i] += ds * v0[4] + a * dy * v0[5];
                du[i] += ds * v0[2] + a * dy * v0[3];
                clock += du[i];
            }
            next = dj;
            result[pos + t * channels] = -.085 * dx[t] * (1 - z * z);
            db = .35 * db - .015 * dx[t] + .05 * clock;
        }
    }
}
