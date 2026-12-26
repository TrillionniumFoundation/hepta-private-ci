/* Numerical reference ABI for the three legal terminal actions, no dispatch. */
#include <fenv.h>
#include <float.h>
#include <math.h>

_Static_assert(FLT_RADIX == 2 && DBL_MANT_DIG == 53 && DBL_MAX_EXP == 1024 &&
               DBL_MIN_EXP == -1021 && sizeof(double) == 8 && FLT_EVAL_METHOD == 0,
               "binary64 with binary64 evaluation required");

static double positive(double x) { return x > 0.0 ? x : 0.0; }

int terminal_f64(double p, double cost, double eta, unsigned mask, double *out) {
    if (!out || mask == 0 || mask > 7 || !isfinite(p) || !isfinite(cost) ||
        !isfinite(eta) || p < 0.0 || p > 1.0 || cost < 0.0 || cost > 2.0 ||
        eta < -1.0 || eta > 3.0 || fegetround() != FE_TONEAREST)
        return -1;
    volatile double tiny = DBL_TRUE_MIN;
    volatile double twice = tiny + tiny;
    if (!(twice > tiny && tiny > 0.0)) return -1;
    volatile double x = cost - eta;
    volatile double l = x + 1.0;
    volatile double r = x - 1.0;
    volatile double diff = positive(l) - positive(r);
    volatile double t = 2.5 * diff;
    volatile double a = 1.0 + t;
    volatile double hinge = 1.0 - fabs(x);
    volatile double rho = 2.5 * positive(hinge);
    volatile double twice_p = 2.0 * p;
    volatile double d = twice_p - 1.0;
    volatile double z = a * d;
    volatile double put = -z - rho;
    volatile double call = z - rho;
    out[0] = a;
    out[1] = rho;
    out[2] = put;
    out[3] = call;
    const double scores[3] = {0.0, put, call};
    int best = -1;
    for (int j = 0; j < 3; ++j)
        if ((mask & (1U << j)) && (best < 0 || scores[j] > scores[best]))
            best = j;
    return best;
}
