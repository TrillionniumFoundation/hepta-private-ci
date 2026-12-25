// Independent replay of the random stream. Measure proximity without using the FP reference.
#include "renewal_hia.cpp"
#include <vector>

extern "C" int interval(const double *u, const double *y, const double *du,
                        const std::uint32_t *events, double *rad, int width, int samples, int steps,
                        int n, u64 seed) {
    if (!u || !y || !du || !events || !rad || width != 24 || samples <= 0 || samples > 100000 ||
        steps != 8 || n < 2 || n > 8192 || n % 2)
        return 1;
    int lanes = width * samples;
    std::vector<int> lower(lanes, n / 2), upper(lanes, n / 2);
    for (int t = 0; t < steps; t++) {
        std::mt19937_64 rng(seed + u64(t));
        for (int i = 0; i < lanes; i++) {
            int j = t * lanes + i;
            double b = t ? y[j - lanes] / 6 + .375 : .5;
            double d = du[t * width + (i % width)] + (t ? .35 * rad[j - lanes] / 6 : 0);
            if (!(b >= 0 && b <= 1 && d >= 0 && d <= 10 && std::isfinite(u[j])))
                return 2;
            u64 p =
                renewal_price(u64(b * Q + .5), u64((std::clamp(u[j], -24., 24.) + 24.) * Q + .5));
            if (p == reject)
                return 3;
            double f = double(p & mask) * scale;
            double df = .75 * d + 3.31e-7;
            int lo = lower[i], hi = upper[i], hmin = 0, hmax = 0, nextmin = 0, nextmax = 0;
            for (int k = 0; k < n; k++) {
                double v = (rng() >> 11) * 0x1p-53;
                bool hit_lo = v < f - df, hit_hi = v <= f + df, release = v < .5;
                hmin += k < lo && hit_lo;
                hmax += k < hi && hit_hi;
                // Every possible ready count uses a prefix. For an undecided position
                // keep both its ready and refractory outcomes.
                nextmin += (k >= hi || !hit_hi) && (k < lo || release);
                nextmax += (k < hi && !hit_lo) || (k >= lo && release);
            }
            int H = int(events[j] >> 16);
            if (hmin > H || H > hmax || nextmin > nextmax || nextmax > n)
                return 4;
            lower[i] = nextmin;
            upper[i] = nextmax;
            double deviation = .1875 * std::max(H - hmin, hmax - H) / n;
            rad[j] = (t ? .25 * rad[j - lanes] : 0) + 6 * (5.15e-7 + .466 * d + deviation);
        }
    }
    return 0;
}

// The subset is sorted by original row so that each skip preserves the original stream.
extern "C" int replay(const double *drive, double *y, const int *idx, int count, int samples,
                      int width, int steps, int n, u64 seed) {
    if (!drive || !y || !idx || count < 1 || samples < count || samples > 100000 || width != 24 ||
        steps != 8 || n < 2 || n > 8192 || n % 2)
        return 1;
    std::vector<int> ready(width * count, n / 2);
    std::vector<double> state(width * count, .5);
    for (int t = 0; t < steps; t++) {
        std::mt19937_64 rng(seed + u64(t));
        int start = 0;
        for (int k = 0; k < count; k++) {
            if (idx[k] < start || idx[k] >= samples)
                return 2;
            rng.discard(u64(idx[k] - start) * width * n);
            start = idx[k] + 1;
            for (int w = 0; w < width; w++) {
                int i = k * width + w, j = t * count * width + i;
                if (!std::isfinite(drive[j]))
                    return 3;
                auto law = exact(.825 - drive[j] - .35 * state[i]);
                int h = 0, l = 0;
                for (int s = 0; s < n; s++) {
                    double v = (rng() >> 11) * 0x1p-53;
                    if (s < ready[i])
                        h += v < law.f;
                    else
                        l += v < .5;
                }
                ready[i] += l - h;
                state[i] = .25 * state[i] + law.s + .1875 * (double(h) / n);
                y[j] = 6 * (state[i] - .375);
            }
        }
    }
    return 0;
}
