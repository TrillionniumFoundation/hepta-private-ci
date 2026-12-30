/* One Python-to-C crossing per block. Every Q48 update still calls the
 * verified HIA q24_lerp for its high quotient, including at the endpoints. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#include <fenv.h>
#include <string.h>

typedef uint64_t (*hia_fn)(uint64_t, uint64_t, uint64_t);

enum { N = 7, C = 14, M = 27, LIMIT = 512 };
#define Q INT64_C(16777216)
#define S (Q * Q)
typedef struct {
    double steady, g, eq, relax;
} Equation;

typedef struct {
    Equation event[2][17];
    double step, readout[3], pool[2], position[LIMIT];
    int64_t gain[M];
    double weight[M], quant_error[M], input_error[M], rounding[M];
} Plan;

typedef struct {
    double b[C], a[C], peak[N], sum[N];
    int64_t theta[C][M];
    double error[M];
    uint64_t n, calls;
} State;

/* Optional bounded output for the NumPy-order readout, at most 16 events. */
typedef struct {
    double b[C], a[C], modes[C][M];
} Trace;
_Static_assert(sizeof(Trace) == 406*sizeof(double), "trace padding");

size_t plan_bytes(void) { return sizeof(Plan); }
size_t state_bytes(void) { return sizeof(State); }

/* Floor residues on powers of two. Only the residues use unsigned conversion.
 * Subtract the residue before division so C truncation also gives floor for
 * negative middle terms. All signed intermediates stay below 2^51. */
static inline int64_t update(hia_fn high, int64_t a, int64_t b, int64_t t) {
    const int64_t ah = a >> 24, bh = b >> 24, th = t >> 24;
    const int64_t al = a & (Q-1), bl = b & (Q-1), tl = t & (Q-1);
    const int64_t h = (int64_t)high((uint64_t)ah, (uint64_t)bh, (uint64_t)th);
    const int64_t top = h*Q + (int64_t)((uint64_t)((bh-ah)*th) & (Q-1));
    const int64_t mid = (bh-ah)*tl + (bl-al)*th;
    const int64_t r1 = (int64_t)((uint64_t)mid & (Q-1));
    const int64_t low = r1*Q + (bl-al)*tl;
    const int64_t r2 = (int64_t)((uint64_t)low & (S-1));
    const int64_t v = top + al + (mid-r1)/Q + (low-r2)/S;
    return v + (r2 > S/2 || (r2 == S/2 && (v & 1)));
}

/* Exported for independent tests of the full integer domain's edge cases. */
int verify_lerp(hia_fn high, const int64_t *abc, size_t n, int64_t *out) {
    if (!high || !abc || !out || n > 1000000) return -1;
    for (size_t i=0; i<n; ++i) {
        const int64_t *v = abc+3*i;
        if ((uint64_t)v[0]>S || (uint64_t)v[1]>S || (uint64_t)v[2]>S) return -2;
        out[i] = update(high, v[0], v[1], v[2]);
    }
    return 0;
}

/* Custom coefficients are only supplied by the Python wrapper for blocks
 * containing nonintegral evidence. Their order is [time,sign,class,field]. */
int process(State *s, const Plan *p, hia_fn high, const double *x,
            size_t n, const Equation *custom, double *out, Trace *trace) {
    if (!s || !p || !high || !x || !out || !n || n > LIMIT || (trace && n>16) ||
        s->n > LIMIT-n || s->calls != s->n*C*M || fegetround() != FE_TONEAREST)
        return -1;
    int integral = 1;
    for (size_t i=0; i<n*N; ++i) {
        if (!(x[i]>=0 && x[i]<=16)) return -2;
        if (x[i] != (int)x[i]) integral = 0;
    }
    if (!custom && !integral) return 1;
    if (!s->n) {
        for (int j=0; j<C; ++j) {
            s->b[j] = .375;
            s->a[j] = 1.;
        }
    }
    for (size_t i=0; i<n; ++i) {
        double mem[C];
        for (int j=0; j<C; ++j) {
            const Equation *e = custom ? custom+i*C+j :
                &p->event[j/N][(int)x[i*N+j%N]];
            const double b = s->b[j], a = s->a[j];
            const double next = b + p->step*(e->steady-b) + e->g*(a-e->eq);
            const double ready = a + e->relax*(e->eq-a);
            if (!(next>=0 && next<=1 && ready>=0 && ready<=1)) return -3;
            s->b[j] = next;
            s->a[j] = ready;
            const int64_t target = (int64_t)nearbyint(next*S);
            double weighted = 0.;
            for (int k=0; k<M; ++k) {
                const int64_t v = update(high, s->theta[j][k], target, p->gain[k]);
                s->calls++;
                s->theta[j][k] = v;
                if (trace) trace[i].modes[j][k] = v*(1.0/S);
                else weighted += (v*(1.0/S))*p->weight[k];
            }
            mem[j] = weighted;
        }
        for (int k=0; k<M; ++k) {
            const double decay = 1.-p->gain[k]*(1.0/S);
            const double error = decay*s->error[k] + p->quant_error[k]
                               + p->input_error[k] + p->rounding[k];
            s->error[k] = error<1. ? error : 1.;
        }
        if (trace) {
            memcpy(trace[i].a, s->a, sizeof(s->a));
            memcpy(trace[i].b, s->b, sizeof(s->b));
            s->n++;
            continue;
        }
        for (int j=0; j<N; ++j) {
            const double fb = 4*(s->b[j]-.375)-4*(s->b[j+N]-.375);
            const double fa = 2*(.75-s->a[j])-2*(.75-s->a[j+N]);
            const double fm = 3*(mem[j]-.375)-3*(mem[j+N]-.375);
            const double ev = p->readout[0]*fb + p->readout[1]*fa + p->readout[2]*fm;
            const double v = ev*p->position[s->n];
            if (!s->n || v>s->peak[j]) s->peak[j] = v;
            s->sum[j] += v;
        }
        s->n++;
    }
    if (trace) return 0;
    for (int j=0; j<N; ++j)
        out[j] = p->pool[0]*s->peak[j] + p->pool[1]*s->sum[j];
    return 0;
}

/* Static comparator. It sees the same drive, scalar positions and pooling.
 * This branch has no HCSN recurrence and calls no HIA code. */
int pool_only(const Plan *p, const double *x, size_t n, double *out) {
    if (!p || !x || !n || n>LIMIT || !out || fegetround() != FE_TONEAREST) return -1;
    double peak[N] = {0}, sum[N] = {0};
    for (size_t i=0; i<n; ++i) {
        for (int j=0; j<N; ++j) {
            const double v = x[i*N+j];
            if (!(v>=0 && v<=16)) return -2;
            const double f = (v/16.)*p->position[i];
            if (!i || f>peak[j]) peak[j] = f;
            sum[j] += f;
        }
    }
    for (int j=0; j<N; ++j)
        out[j] = p->pool[0]*peak[j] + p->pool[1]*sum[j];
    return 0;
}
