#include <stddef.h>
#include <string.h>

/* Row-vector transport and one physical-drift derivative, with final Poisson
 * tail mass placed at the last retained power. Arrays cover the absorbing
 * node as well as all transient nodes. Caller owns all working storage. */
void capped_poisson_action(
    int size, int degree, const double *weights,
    const double *down, const double *stay, const double *up,
    const double *ddown, const double *dstay, const double *dup,
    const double *initial, double *value, double *gradient, double *work)
{
    double *p = work, *q = p + size, *dp = q + size, *dq = dp + size;
    memcpy(p, initial, (size_t)size * sizeof(double));
    memset(dp, 0, (size_t)size * sizeof(double));
    memset(gradient, 0, (size_t)size * sizeof(double));
    for (int i = 0; i < size; ++i) value[i] = weights[0] * p[i];
    for (int k = 1; k <= degree; ++k) {
        for (int i = 0; i < size; ++i) {
            q[i] = p[i] * stay[i];
            dq[i] = dp[i] * stay[i] + p[i] * dstay[i];
            if (i > 0) {
                q[i] += p[i-1] * up[i-1];
                dq[i] += dp[i-1] * up[i-1] + p[i-1] * dup[i-1];
            }
            if (i+1 < size) {
                q[i] += p[i+1] * down[i+1];
                dq[i] += dp[i+1] * down[i+1] + p[i+1] * ddown[i+1];
            }
            value[i] += weights[k] * q[i];
            gradient[i] += weights[k] * dq[i];
        }
        double *swap = p; p = q; q = swap;
        swap = dp; dp = dq; dq = swap;
    }
}
