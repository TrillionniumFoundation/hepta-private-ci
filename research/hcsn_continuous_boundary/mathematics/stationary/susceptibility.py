"""Exact half-line full-law linear response, including the deterministic delay.

This is a frequency-domain linearization about a stationary renewal law. It
does not replace the full law by finitely many dynamical moments.
"""
import mpmath as mp

from stationary import Contract


def _response(s, boundary, contract=Contract()):
    """Return event-rate and C/R response per unit boundary displacement.

    Positive real s suffices for the unstable-eigenvalue existence test.
    Complex s away from the negative real branch cut gives frequency response.
    The zero and resonant limits are evaluated by analytic continuation.
    """
    c = contract
    c.validate()
    s, b = mp.mpc(s), mp.mpf(boundary)
    v, D = mp.mpf(-c.drift), mp.mpf(c.sigma)**2/2
    r, q, a, tau = map(mp.mpf, (c.discount, c.reward, c.reset, c.delay))
    g = a-b
    if g <= 0:
        raise ValueError("Positive reset gap required")
    k = 2*r/(mp.sqrt(v*v+4*D*r)+v)
    delta, missing = mp.exp(-r*tau), -mp.expm1(-r*tau)
    H = mp.exp(-k*g)
    psi, psi_b = 2*H-H*H, 2*k*H*(1-H)
    amp = missing/(1-delta*psi)
    amp_b = missing*delta*psi_b/(1-delta*psi)**2
    j = 1/(tau+g/v)
    scale = q/(r*k)*(k*c.call_reference_length+mp.expm1(-k*c.call_reference_length))

    def occupation(lam):
        return -mp.expm1(-lam*g)/(D*lam*lam+v*lam)

    def nonzero(z):
        kz = 2*z/(mp.sqrt(v*v+4*D*z)+v)
        Hz = mp.exp(-kz*g)
        flow = j*kz/(-mp.expm1(-z*tau-kz*g))
        delay = mp.exp(-z*tau)
        A = -mp.expm1(-kz*g)/z
        # Cancellation-free zero-frequency forms of the backward values.
        d = 2/(mp.sqrt(v*v+4*D*z)+v)
        w = kz*g
        E = -mp.expm1(-w)/w
        E2 = (mp.expm1(-w)+w)/w**2
        unit = (g*d*E, d*Hz, g*d*d*E)
        linear = (g*D*d*d+v*g*g*d*d*E2,
                  D*d*d+v*g*d*d*E,
                  D*g*d*d/v+D*g*d**3+v*g*g*d**3*E2)

        def exponential(lam):
            difference = kz-lam
            divided = -mp.expm1(-difference*g)/difference if difference else g
            Hlam, denominator = mp.exp(-lam*g), D*(kz+lam)+v
            return (Hlam*divided/denominator,
                    Hlam*(mp.exp(-difference*g)-lam*divided)/denominator,
                    ((D*lam+v)*Hlam*divided-D*(1-Hlam))
                    /((D*kz+v)*(D*lam+v)*denominator))

        def active(triple):
            U, Uy, integral_Uy = triple
            return -z*j*integral_Uy+delay*flow*U-j*Uy

        ek, e2k = exponential(k), exponential(2*k)
        call = q/(r*k*scale)*(k*active(linear)+active(ek)-active(unit))
        risk = amp*(2*active(ek)-active(e2k))
        intervention = q/r*(b+D*k/r)
        call_reset = q/(r*k)*(k*g+mp.expm1(-k*g))
        Ua, Ua_b = intervention+call_reset, q*H/r
        Ra, Ra_b = amp*psi, amp_b*psi+amp*psi_b
        if z == r:
            delayed_discount_integral = tau*mp.exp(-r*tau)
        else:
            delayed_discount_integral = (mp.exp(-r*tau)-mp.exp(-z*tau))/(z-r)
        delay_integral = -mp.expm1(-z*tau)/z
        call += (j*(Ua_b*missing/r-q/r*tau)
                 +flow*(Ua*delayed_discount_integral-intervention*delay_integral))/scale
        risk += amp_b*j*(2*occupation(k)-occupation(2*k))
        risk += j*Ra_b*missing/r+flow*Ra*delayed_discount_integral
        return flow, call, risk

    if s == 0:
        # The normalized mass tangent removes the conservation zero mode.
        with mp.workdps(mp.mp.dps+50):
            vals = nonzero(mp.mpf('1e-20'))
        return tuple(+val for val in vals)
    return nonzero(s)


def response(s, boundary, contract=Contract()):
    """Safe public entry even when the caller leaves mpmath at 15 digits.

    An earlier implementation depended on caller precision near zero and the
    field resonance. Analytic divided differences remove the resonance; the
    local precision guard protects the remaining elementary cancellations.
    """
    magnitude = abs(mp.mpc(s))
    digits = max(mp.mp.dps,60)
    if magnitude and magnitude < 1:
        digits = max(digits,30-2*int(mp.floor(mp.log10(magnitude))))
    with mp.workdps(digits):
        return _response(s,boundary,contract)


def characteristic(s, boundary, call_gain, risk_gain, self_link=0., alpha=1.5, contract=Contract()):
    c = contract
    b = mp.mpf(boundary)
    span = mp.mpf(c.boundary_high)-mp.mpf(c.boundary_low)
    u = (b-mp.mpf(c.boundary_low))/span
    _, call, risk = response(s, b, c)
    return s+alpha-alpha*span*u*(1-u)*(-call_gain*call+risk_gain*risk+2*self_link/span)
