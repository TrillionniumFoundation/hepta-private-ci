"""All-domain certificate. Integer outward rounding in the nonlinear stage.
Rational bounds in the field stage. Floating point is only for display."""
from fractions import Fraction as Q
import math
from single import ROLES, LOW, HIGH, ORDER, check, profile, response

S = 1 << 160
DEN = 1 << 53
ETA = Q(1, DEN)
A = Q(13, 327680)
C = Q(3, 10)
D = Q(1, 64)
TINY = Q(1, S)


def ceil(a, b):
    return -((-a)//b)


class Span:
    """Endpoints are integers in units of 1/S."""
    def __init__(self, lo, hi):
        check(lo <= hi, "empty interval")
        self.l, self.h = lo, hi

    def size(self):
        return max(abs(self.l), abs(self.h))

    def __neg__(self):
        return Span(-self.h, -self.l)

    def __add__(self, b):
        return Span(self.l+b.l, self.h+b.h)

    def __mul__(self, b):
        vals = (self.l*b.l, self.h*b.l, self.l*b.h, self.h*b.h)
        return Span(min(vals)//S, ceil(max(vals), S))

    def __truediv__(self, b):
        check(b.l > 0, "division needs positive denominator")
        return self * Span(S*S//b.h, ceil(S*S, b.l))

    def widen(self, step):
        return Span(self.l-step, self.h+step)


ZERO = Span(0, 0)
ONE = Span(S, S)


class Track:
    """Exact function, exact derivative enclosures, absolute binary64 error."""
    def __init__(self, val, slope=ZERO, err=0, rounded=False):
        self.v = val
        self.d = slope
        self.err = err + (1+ceil(val.size()+err, DEN) if rounded else 0)

    @staticmethod
    def literal(p, q):
        return Track(Span(p*S//q, ceil(p*S, q)), rounded=True)

    @staticmethod
    def cast(b):
        if isinstance(b, Track):
            return b
        check(type(b) is int and abs(b) < DEN, "integer scalar")
        return Track(Span(b*S, b*S))

    def __neg__(self):
        return Track(-self.v, -self.d, self.err)

    def __add__(self, b):
        b = Track.cast(b)
        return Track(self.v+b.v, self.d+b.d, self.err+b.err, True)

    __radd__ = __add__

    def __sub__(self, b):
        return self + (-b)

    def __rsub__(self, b):
        return b + (-self)

    def __mul__(self, b):
        b = Track.cast(b)
        err = ceil(self.v.size()*b.err+b.v.size()*self.err+self.err*b.err, S)
        return Track(self.v*b.v, self.v*b.d+self.d*b.v, err, True)

    __rmul__ = __mul__

    def __truediv__(self, b):
        b = Track.cast(b)
        check(b.v.l > b.err, "binary denominator")
        q = self.v/b.v
        err = ceil(self.err*S + q.size()*b.err, b.v.l-b.err)
        return Track(q, (self.d+(-(q*b.d)))/b.v, err, True)

    def with_tail(self, arg):
        # For e^t and integral_0^1 e^(rt) dr. Bound exp(2)<8.
        check(arg.v.size() <= 2*S, "Taylor radius")
        value = ceil(8*2**(ORDER+1)*S, math.factorial(ORDER+1))
        slope = ceil(8*2**ORDER*arg.d.size(), math.factorial(ORDER))
        return Track(self.v.widen(value), self.d.widen(slope), self.err+value)


def envelope(bins=256):
    # Domain [-1/5,1/2]. No samples, every real point in every bin.
    vals = []
    def interior(*channels):
        for x in channels:
            check(0 < x.v.l-x.err and x.v.h+x.err < S, "would touch clip")
    for j in range(bins):
        lo, hi = -2*bins+7*j, -2*bins+7*(j+1)
        v = Span(lo*S//(10*bins), ceil(hi*S, 10*bins))
        vals.append(response(Track(v, ONE), Track.literal, interior))
    lower = Q(min(x.d.l for x in vals), S)
    upper = Q(max(x.d.h for x in vals), S)
    check(0 < lower <= upper, "strict monotonicity")
    amp = Q(max(x.v.size() for x in vals), S)
    fp = Q(max(x.err for x in vals), S)
    return lower, upper, amp, fp


def sqrt_pair(r):
    k = math.isqrt(r.numerator*S*S//r.denominator)
    return Q(k, S), Q(k+1, S)


def gamma(n):
    return Q(n, DEN-n)


def bounds(field, role, row, fp):
    caps = profile(role)
    i = ROLES.index(role)
    eps, b, g = map(Q, (field.eps, float(field.b[i]), float(field.g[i])))
    h = [Q(float(x)) for x in field.h[i]]
    gram_err = max(sum(abs(Q(float(x))-(D if j == k else 0)) for k, x in enumerate(r))
                   for j, r in enumerate(field.gram))
    check(gram_err < D, "positive definiteness")
    rho = sqrt_pair(D+eps)
    coeffs = [5*A*w*m for w, m in zip(row, caps)] + [Q(0)]*(32-len(row))
    # Includes spare and all zero coordinates. No assumption of exact inverse.
    residual = [max(abs(v-w*r) for r in rho) for v, w in zip(h, coeffs)]
    rerr = sqrt_pair(sum(x*x for x in residual))[1]
    hn = sqrt_pair(sum(x*x for x in h))[1]
    maxscore = max(sum(max(0, sign*w*m) for w, m in zip(row, caps)) for sign in (1, -1))
    delta = Q(61, 10**9) if fp else 0
    roundoff = gamma(256) if fp else 0
    eta = ETA if fp else 0
    # Full binary64 square norm, subtraction and square root of the slack.
    check(len(row) <= 18 and gamma(256)*Q(18, 7) < Q(1, 10**12), "encoder slack")
    check((1+Q(1, 10**12))*(1+Q(1, 2**24))-1 <= Q(61, 10**9), "F32 radius")
    slack = (roundoff*((D+gram_err)*(1+delta)**2+eps)+TINY) if fp else 0
    rl = sqrt_pair((D-gram_err)*(1-delta)**2+eps-slack)[0]*(1-eta)
    rh = sqrt_pair((D+gram_err)*(1+delta)**2+eps+slack)[1]*(1+eta)
    check(rl > 0, "RMS lower")
    radius = max(abs(rho[0]-rh), abs(rho[1]-rl))
    ndiff = rerr + hn*(delta+roundoff*(1+delta)) + (TINY if fp else 0)
    qdiff = (ndiff+A*maxscore*radius)/rl
    final = gamma(4)*(A*maxscore+qdiff+abs(b))+TINY if fp else 0
    drv = qdiff + abs(b-C) + final
    return gram_err, rerr, drv, g


def up(x):
    return math.nextafter(float(x), math.inf) if x else 0.0


def down(x):
    return math.nextafter(float(x), -math.inf)


def certify(rows, fields):
    low, high, amp, fp_err = envelope()
    domain = {}
    for role, w in rows.items():
        caps = profile(role)
        m = sum(min(0, a*b) for a,b in zip(caps, w))
        n = sum(max(0, a*b) for a,b in zip(caps, w))
        check(LOW <= m <= n <= HIGH, "outside codebook")
        domain[role] = dict(minimum=m, maximum=n, count=math.prod(a+1 for a in caps))
    out = dict(domain=domain, events_per_scale=sum(d["count"] for d in domain.values()),
               derivative_min_lower=down(low), derivative_max_upper=up(high),
               signal_abs_upper=up(amp), binary64_kernel_error_upper=up(fp_err),
               bins=256, order=ORDER, real_book_step_lower=down(3*low*A))
    from source_bound import exp_path, K
    exp_error = exp_path()
    out["conditional_special_relative_error_assumption"] = 1/K
    out["conditional_kernel_error_upper"] = up(exp_error)
    for fp, name, trunc in ((False, "real", 0), (True, "ieee", fp_err),
                            (True, "conditional_exp", exp_error)):
        eta, tiny = (ETA, TINY) if fp else (0, 0)
        db = gamma(4)*(C + A*max(abs(LOW), abs(HIGH))) + TINY if fp else 0
        check(C+A*LOW-db > Q(-1,5) and C+A*HIGH+db < Q(1,2), "book drives")
        eb = 3*(trunc+high*db)+eta*3*(amp+trunc)+tiny
        gap = 3*low*A-2*eb
        cutoff = Q(9,20)*gap*(1-eta)**3-4*tiny
        mid = 2*eta*(3*amp+eb)+2*tiny
        check(cutoff > 0, "book separation")
        record = dict(book_error_upper=up(eb), threshold_lower=down(cutoff), by_scale={})
        for scale, f in fields.items():
            cells = {}
            for role, row in rows.items():
                ge, he, du, g = bounds(f, role, row, fp)
                check(C+A*LOW-du > Q(-1,5) and C+A*HIGH+du < Q(1,2), "field drives")
                ey = abs(g)*(trunc+high*du) + abs(g-3)*amp + eta*abs(g)*(amp+trunc)+tiny
                residual = (ey+eb)*(1+eta)+tiny
                margin = min(cutoff-residual, gap/2-mid-(ey+eb))
                check(margin > 0, "unproved " + name + " " + scale + " " + role)
                cells[role] = dict(gram_norm_upper=up(ge), h_error_upper=up(he),
                                   drive_error_upper=up(du), residual_upper=up(residual),
                                   decoding_margin_lower=down(margin))
            record["by_scale"][scale] = cells
        out[name] = record
    return out
