// Width-16 scalar FP64 reference accelerator. The Python wrapper checks shapes.
// The cubic table stores (call a,b,c,d, panic a,b,c,d) per interval.
#include <algorithm>
#include <cmath>
#include <cstddef>

namespace {
constexpr int H = 16;
constexpr int intervals = 5120;
constexpr double inv_step = 1024.0;

inline double value(const double* c, double dx) {
    return ((c[0] * dx + c[1]) * dx + c[2]) * dx + c[3];
}

inline double slope(const double* c, double dx) {
    return (3.0 * c[0] * dx + 2.0 * c[1]) * dx + c[2];
}
} // namespace

// m includes a zero initial row for each sequence. cache has three planes,
// storing v, dCall/dx and dPanic/dx. Stats are crossing counts and extrema.
extern "C" int hx_forward(std::size_t n, std::size_t t, const double* cfg,
                          const double* coeff, const double* pre, const double* w,
                          double* m, double* cache, double* stats) {
    const double rest = cfg[0], dt = cfg[1], rate = cfg[2], rho = cfg[3], scale = cfg[4];
    const double drive = cfg[5], c0 = cfg[6], p0 = cfg[7], k = cfg[8], g = cfg[9];
    const std::size_t stride = n * t * H;
    double low = rest, high = rest, count = 0., any = 0., repeat = 0.;
    for (std::size_t i = 0; i < n; ++i) {
        double x[H], adapt[H] = {};
        std::size_t crossings[H] = {};
        std::fill_n(x, H, rest);
        auto* msg = m + i * (t + 1) * H;
        std::fill_n(msg, H, 0.0);
        for (std::size_t j = 0; j < t; ++j, msg += H) {
            const auto offset = (i * t + j) * H;
            double rec[H] = {};
            for (int p = 0; p < H; ++p) {
                for (int q = 0; q < H; ++q) {
                    rec[q] += msg[p] * w[p * H + q];
                }
            }
            for (int q = 0; q < H; ++q) {
                if (!(x[q] <= 5.0)) {
                    return 1;
                }
                const double z = std::max(0.0, x[q]);
                const int cell = std::min(static_cast<int>(z * inv_step), intervals - 1);
                const double u = z - cell / inv_step;
                const auto* c = coeff + 8 * cell;
                const double v = std::tanh(pre[offset + q] + rec[q]);
                const double regen = g * (value(c + 4, u) - p0);
                const double next = x[q] + dt * (
                    -(x[q] - rest) - k * (value(c, u) - c0) - regen + adapt[q] + drive * v);
                if (!std::isfinite(next)) {
                    return 2;
                }
                adapt[q] += dt * rate * (regen - adapt[q]);
                msg[H + q] = (1.0 - rho) * msg[q] + rho * (next - rest) / scale;
                cache[offset + q] = v;
                cache[stride + offset + q] = slope(c, u);
                cache[2 * stride + offset + q] = slope(c + 4, u);
                crossings[q] += (x[q] > 0.0 && next <= 0.0);
                low = std::min(low, next);
                high = std::max(high, next);
                x[q] = next;
            }
        }
        for (auto c : crossings) {
            count += static_cast<double>(c);
            any += c > 0;
            repeat += c >= 2;
        }
    }
    stats[0] = count;
    stats[1] = any;
    stats[2] = repeat;
    stats[3] = low;
    stats[4] = high;
    return 0;
}

extern "C" void hx_backward(std::size_t n, std::size_t t, const double* cfg,
                            const double* w, const double* cache,
                            const double* dfeatures, double* du) {
    const double dt = cfg[1], rate = cfg[2], rho = cfg[3], scale = cfg[4];
    const double drive = cfg[5], k = cfg[8], g = cfg[9];
    const std::size_t stride = n * t * H;
    for (std::size_t i = 0; i < n; ++i) {
        double dx[H] = {}, da[H] = {}, dm[H], dmean[H];
        for (int q = 0; q < H; ++q) {
            dmean[q] = dfeatures[2 * i * H + q] / t;
            dm[q] = dfeatures[(2 * i + 1) * H + q];
        }
        for (std::size_t j = t; j-- > 0;) {
            const auto offset = (i * t + j) * H;
            for (int q = 0; q < H; ++q) {
                const double v = cache[offset + q];
                const double dc = cache[stride + offset + q];
                const double dp = cache[2 * stride + offset + q];
                dm[q] += dmean[q];
                const double adj = dx[q] + (rho / scale) * dm[q];
                du[offset + q] = dt * drive * (1.0 - v * v) * adj;
                dx[q] = adj * (1.0 - dt * (1.0 + k * dc + g * dp)) + da[q] * (dt * rate * g * dp);
                da[q] = dt * adj + (1.0 - dt * rate) * da[q];
            }
            for (int p = 0; p < H; ++p) {
                double sum = 0.0;
                for (int q = 0; q < H; ++q) {
                    sum += du[offset + q] * w[p * H + q];
                }
                dm[p] = (1.0 - rho) * dm[p] + sum;
            }
        }
    }
}
