/* Fixed 32-interval walk. One lane per sample and neuron, unit stride in time.
 * Interface is private to renewal_native.py. Inputs and outputs never alias. */
#include <math.h>
#include <stddef.h>

enum { N = 31, END = 30, CENTER = 15, MAX_STEPS = 128 };
static const double rho = 1.6 / (1.6 + 0.8);

static void rates(const double *p, double *a, double *c) {
    double square = (16. * p[1]) * (16. * p[1]);
    *a = (square + 16. * p[0]) / 1.6;
    *c = (square - 16. * p[0]) / 1.6;
}

/* Solve with two RHS, then apply the rank-one correction. In adjoint mode
 * transpose both the tridiagonal part and the rank-one update. */
static void solve(double a, double c, double *x, int adjoint) {
    double z[N] = {0.}, inv[N];
    const double down = adjoint ? c : a;
    const double up = adjoint ? a : c;
    const double d = 1. + a + c;
    if (adjoint) {
        z[0] = rho * c;
        z[END] = rho * a;
    } else {
        z[CENTER] = rho;
    }
    inv[0] = 1. / d;
    x[0] *= inv[0];
    z[0] *= inv[0];
    for (int i = 1; i < N; ++i) {
        inv[i] = 1. / (d - down * up * inv[i-1]);
        x[i] = (x[i] + down * x[i-1]) * inv[i];
        z[i] = (z[i] + down * z[i-1]) * inv[i];
    }
    for (int i = END-1; i >= 0; --i) {
        x[i] += up * inv[i] * x[i+1];
        z[i] += up * inv[i] * z[i+1];
    }
    double t = adjoint ? x[CENTER] / (1. - z[CENTER])
                       : (c * x[0] + a * x[END]) / (1. - c * z[0] - a * z[END]);
    for (int i = 0; i < N; ++i) x[i] += z[i] * t;
}

static int lane(int steps, const double *theta, double *out, double *saved) {
    double x[N] = {0.};
    x[CENTER] = 1.;
    double rest = 0.;
    for (int j = 0; j < steps; ++j) {
        double a, c;
        rates(theta + 2*j, &a, &c);
        x[CENTER] += rho * rest;
        solve(a, c, x, 0);
        const double upper = a * x[END], lower = c * x[0];
        double total = 0.;
        for (int i = 0; i < N; ++i) {
            if (saved) saved[N*j+i] = x[i];
            total += x[i];
        }
        rest = (1. - rho) * (rest + upper + lower);
        if (!(upper > 0. && lower > 0. && fabs(total + rest - 1.) < 1e-8)) return 2;
        if (out) {
            out[2*j] = log(upper / total);
            out[2*j+1] = log(lower / total);
        }
    }
    return 0;
}

static void reverse(int steps, const double *theta, const double *saved,
                    const double *v, double *grad) {
    double w[N] = {0.};
    double dr = 0.;
    for (int j = steps-1; j >= 0; --j) {
        double a, c;
        rates(theta + 2*j, &a, &c);
        const double *y = saved + N*j;
        double total = 0.;
        for (int i = 0; i < N; ++i) total += y[i];
        double active = -(v[2*j] + v[2*j+1]) / total;
        for (int i = 0; i < N; ++i) w[i] += active;
        dr *= (1. - rho);
        const double top = v[2*j] / (a * y[END]) + dr;
        const double bot = v[2*j+1] / (c * y[0]) + dr;
        w[END] += a * top;
        w[0] += c * bot;
        solve(a, c, w, 1);
        dr += rho * w[CENTER];
        double da = y[END] * (top + rho * w[CENTER] - w[END]);
        double dc = y[0] * (bot + rho * w[CENTER] - w[0]);
        for (int i = 0; i < END; ++i) {
            double delta = w[i+1] - w[i];
            da += y[i] * delta;
            dc -= y[i+1] * delta;
        }
        grad[2*j] = 10. * (da - dc);
        grad[2*j+1] = 320. * theta[2*j+1] * (da + dc);
    }
}

int run_walk(size_t lanes, int steps, const double *theta, double *out,
             double *saved, const double *v, double *grad) {
    if (!theta || !lanes || steps < 1 || steps > MAX_STEPS) return 1;
    if ((v && (!grad || out)) || (!v && (!out || grad))) return 1;
    double scratch[N * MAX_STEPS];
    for (size_t i = 0; i < lanes; ++i) {
        size_t pos = 2 * i * steps;
        double *cache = saved ? saved + N * i * steps : NULL;
        if (!v || !saved) {
            if (v) cache = scratch;
            int error = lane(steps, theta+pos, out ? out+pos : NULL, cache);
            if (error) return error;
        }
        if (v) reverse(steps, theta+pos, cache, v+pos, grad+pos);
    }
    return 0;
}
