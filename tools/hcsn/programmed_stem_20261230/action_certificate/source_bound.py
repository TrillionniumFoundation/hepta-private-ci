"""Conditional roundoff audit of the alternate exponential evaluation order.
Never imports upstream code. Only invoked after the common proof module loads."""
from fractions import Fraction as Q
from proof import S, ZERO, ONE, Span, Track, ceil
from single import series, check

K = 1 << 40
BUDGET = S//K
cn = Track.literal


def expneg(x, complement=False, known=None):
    # x <= 0 includes its evaluation error. Both exp and 1-exp are 1-Lipschitz.
    check(x.v.h + x.err <= 0, "nonpositive exponent")
    val = series(Track(x.v), 0, cn).v if known is None else known
    return Track(ONE + (-val) if complement else val, ZERO, x.err+BUDGET)


def pow01(x, p):
    check(0 <= x.v.l-x.err <= x.v.h+x.err <= S, "power range")
    val = ONE
    for _ in range(p):
        val = val*x.v
    return Track(val, ZERO, p*x.err+BUDGET)


def divided(gap):
    # phi(t) = integral_0^1 exp(-rt) dr. On [-.5,.5], phi < 2, |phi'| < 1.
    check(gap.v.size()+gap.err <= S//2, "divided difference range")
    val = series(Track(-gap.v), 1, cn).v
    return Track(val, ZERO, gap.err + 4*BUDGET)


def exp_path(bins=256):
    peak = 0
    for j in range(bins):
        left, right = -2*bins+7*j, -2*bins+7*(j+1)
        d = Track(Span(left*S//(10*bins), ceil(right*S, 10*bins)))
        y = cn(33,40) - d
        z, q = expneg(-y), expneg(-y, True)
        # The exact value of exp(-3y) is z^3. Bound its error as one
        # independent library call at the separately rounded argument.
        e3 = expneg(-3*y, known=z.v*z.v*z.v)
        poly = cn(469,2474)*(2+z) + cn(2944,11133)*(3+2*z+z*z)
        option = pow01(q, 2)*poly + cn(640,3711)*(y*pow01(z, 4)-q)
        opposite = (1+3*y)*e3
        barrier = (cn(5,8)+cn(1,2)*y)*z*z
        dt = cn(1,20) + cn(19,20)*cn(1,2)
        a = cn(1,2) + barrier
        eq = cn(1,2)/a
        level = (3*option+9*opposite+4*eq*barrier)/16
        decay = cn(-3,4)*dt
        retain, release = expneg(decay), expneg(decay, True)
        trans = cn(3,16)*barrier*dt*retain*divided((a-cn(3,4))*dt)
        source = release*level - trans*eq
        out = retain*cn(1,2) + trans*cn(1,2) + source
        # Other state is tested in the source but cannot feed back at step one.
        other = expneg(-a*dt)*cn(1,2) + expneg(-a*dt, True)*eq
        for u in (option, opposite, barrier, out, other):
            check(0 < u.v.l-u.err and u.v.h+u.err < S, "inside clipping/state interval")
        peak = max(peak, (out - cn(3,8)).err)
    return Q(peak, S)
