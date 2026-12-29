"""Failure witnesses for stronger claims. None is a benchmark or a training job."""
import mpmath as mp
import numpy as np
from tools.hcsn.renewal_evidence_20261228 import runtime


def rounded():
    x = np.zeros((2, 2048, 1), np.float32)
    clock = np.full_like(x, -4)
    u = np.array([[0.], [1.]], np.float32)
    _, state = runtime.scan(x, clock, (u, u))
    _, again = runtime.scan(x[:, :1], clock[:, :1], state)
    if not np.array_equal(state, again) or np.ptp(state[1]) < 1.e-7:
        raise ArithmeticError('expected distinct F32 fixed points')
    return dict(drive=0, clock=-4, steps=2048, initial=[[0, 0],[1, 1]],
                final=np.stack(state, axis=-1)[:, 0].tolist(),
                ready_gap=float(np.ptp(state[1])), unchanged_on_next_step=True)


def domain_failure():
    """Finite but outside the certified drive range of the three specific weights."""
    d = np.full((1,1,1), -14., np.float32)
    t = np.full_like(d, -13.9079)
    initial = np.full((1,1), .5, np.float32), np.ones((1,1),np.float32)
    *_, da, ra = runtime.coefficients(d,t)
    value = float((da+ra).item())
    try:
        runtime.scan(d,t,initial)
    except ArithmeticError as e:
        if str(e) == 'state bound' and value > 1:
            return dict(drive=float(d.item()), clock=float(t.item()), ready=value,
                        error=str(e), in_edited_profile_bound=False)
        raise
    raise ArithmeticError('F32 example did not reproduce on this math library')


def switch():
    """Two-layer alternating input with a hard-switch crossing. All scalars in 100 digits."""
    with mp.workdps(100):
        f, exp, sqrt = mp.mpf, mp.exp, mp.sqrt
        dt, u = f(21)/40, f('0.0001')
        db = exp(-f(3)*dt/4)
        threshold = f(1)/4 + u/dt
        offset = f(33)/40

        def hit(d):
            x = offset-d
            return (f(5)/8+x/2)*exp(-2*x) if x >= 0 else 1-f(3)/8*exp(2*x)

        d_star = mp.findroot(lambda d: hit(d)-threshold, (0, f('.4')))
        if abs(hit(d_star)-threshold) > f('1e-90'):
            raise ArithmeticError('inverse hit')
        he = hit(d_star+1/sqrt(2))
        def stationary(h):
            return 1/(1+2*h)
        def decay(h):
            return exp(-(.5+h)*dt)
        def coeff(h, inside, v=None):
            if v is None:
                v = (h-.25)*dt
            phi = (1-v/2+v*v/6-v**3/24) if inside else -mp.expm1(-v)/v
            return f(3)/16*h*dt*db*phi
        go, gi = coeff(threshold, False, u), coeff(threshold, True, u)
        ao, ae = stationary(threshold), stationary(he)
        ro, re = decay(threshold), decay(he)
        apre = (re*(1-ro)*ao+(1-re)*ae)/(1-re*ro)
        limit = (gi-go)*(apre-ao)/(1-db**2)
        # The exact trajectory uses equality on odd steps. The perturbed
        # trajectory takes the inner branch because the drive is lower.
        b, a, bp, ap = [f('.5')]*4
        eps = f('1e-6')
        initial_difference = -f('1e-8')
        for t in range(1, 302):
            odd = t%2 == 1
            x = f(0) if odd else f('.001')
            hp = x+3/sqrt(2)*initial_difference*db**t
            ref = threshold if odd else he
            dp = d_star+hp/sqrt(eps+hp**2)
            h = hit(dp)
            if (abs((h-.25)*dt) < u) != odd:
                raise ArithmeticError('branch assumption')
            def run(drive, H, cross, bb, aa):
                y = max(f(0), offset-drive)
                z = exp(-y)
                c = 1-f(32375)/22266*z+f(469)/2474*z**3+(f(2944)/11133+f(640)/3711*y)*z**4
                p = (1+3*y)*exp(-3*y)
                star = stationary(H)
                beq = (3*c+9*p+4*H*star)/16
                return db*bb+(1-db)*beq+cross*(aa-star), star+decay(H)*(aa-star)
            b,a = run(d_star if odd else d_star+1/sqrt(2), ref,
                      go if odd else coeff(he,False),b,a)
            bp,ap = run(dp,h,coeff(h,odd),bp,ap)
        if limit <= 0 or abs((bp-b)-limit) > f('1e-45'):
            raise ArithmeticError('periodic jump')
        # Unweighted state gain: same first layer, second drive N(h_1)
        # and fixed a_2 at the equilibrium for drive zero.
        h0 = hit(f(0))
        gain = ((1-decay(h0))/(.5+h0)*stationary(h0)*(.75+offset)
                *exp(-2*offset)*3*db/sqrt(2*eps))
        if gain <= 1:
            raise ArithmeticError('unweighted contraction counterexample')
        return {name:mp.nstr(value, 35) for name,value in dict(
            drive_odd=d_star, hit_odd=threshold, hit_even=he, ready_before_odd=apre,
            stationary_odd=ao, inner_minus_outer_g=gi-go, odd_limit_delta_b=limit,
            step301_delta_b=bp-b, layer1_step301_delta_b=initial_difference*db**301,
            unweighted_two_layer_abs_partial=gain).items()}
