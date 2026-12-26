"""High-precision closed resolvent, independent of the native local quadrature."""
import mpmath as mp


def oracle(values):
    r, delta, tax, coupon, principal, sigma, liquidity, maturity, x = values
    s2, rate = sigma * sigma, r + liquidity
    a = (r - delta) / s2 - mp.mpf("0.5")
    z, h = mp.sqrt(a*a + 2*r/s2), mp.sqrt(a*a + 2*rate/s2)
    eta, gamma, u = z-a, z+a, sigma*mp.sqrt(maturity)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = mp.exp(-rate*maturity)*(p-w)
    l, s_flow = (1-tax)*coupon+p-w-d, coupon+p-w-d
    cdf = lambda v: mp.erfc(-v/mp.sqrt(2))/2

    def tail(y, root, at):
        def normal(s):
            return mp.exp((s-a)*at)*cdf(-at/u-s*u)
        common = mp.exp((root*root-y*y)*u*u/2)*normal(root)
        result = 0
        for s in (y, -y):
            vs = normal(s)
            if root == s:
                gauss = mp.exp(-a*at-(at/u)**2/2-(s*u)**2/2)/mp.sqrt(2*mp.pi)
                result += -(at+s*u*u)*vs+u*gauss
            else:
                result += (vs-common)/(root-s)
        return result

    uq, tq = tail(a,h,0), tail(h,h,0)
    recovery = (s_flow/(h-a)+d*uq+w*tq)/(s2*(1+h+a)/2+tq/maturity)
    ur, tr = tail(a,z,0), tail(h,z,0)
    boundary = (l/eta+d*ur+(w-recovery/maturity)*tr)*(eta-1)/delta
    alpha, infinity = recovery/boundary, s_flow/rate
    if mp.re(x) <= 0:
        return [boundary, alpha, mp.mpf(0), 1-recovery*mp.exp(x)/infinity]
    j = w-recovery/maturity
    decay = mp.exp(-gamma*x)
    forward = delta*boundary*mp.exp(x)/(eta-1)-l/eta-d*tail(a,z,x)-j*tail(h,z,x)
    forward0 = delta*boundary/(eta-1)-l/eta-d*ur-j*tr
    back = delta*boundary*(mp.expm1(x)-mp.expm1(-gamma*x))/(1+gamma)+l*mp.expm1(-gamma*x)/gamma
    back -= d*(decay*tail(a,-z,0)-tail(a,-z,x))+j*(decay*tail(h,-z,0)-tail(h,-z,x))
    equity = (forward+back-decay*forward0)/(z*s2)
    gq, etaq = h+a, h-a
    decayq = mp.exp(-gq*x)
    frontq = s_flow/etaq+d*tail(a,h,x)+j*tail(h,h,x)
    frontq0 = s_flow/etaq+d*uq+j*tq
    backq = -s_flow*mp.expm1(-gq*x)/gq
    backq += d*(decayq*tail(a,-h,0)-tail(a,-h,x))+j*(decayq*tail(h,-h,0)-tail(h,-h,x))
    aggregate = recovery*decayq+(frontq+backq-decayq*frontq0)/(h*s2)
    return [boundary, alpha, equity/boundary, 1-aggregate/infinity]


def integral_oracles(values):
    """Independent E from its ODE Green integral, M from individual maturities."""
    r, delta, tax, coupon, principal, sigma, liquidity, maturity, x = values
    boundary, alpha = oracle(values)[:2]
    recovery, rate = boundary*alpha, r+liquidity
    a = (r-delta)/sigma**2-mp.mpf("0.5")
    z, h = mp.sqrt(a*a+2*r/sigma**2), mp.sqrt(a*a+2*rate/sigma**2)
    w, p = coupon/(maturity*rate), principal/maturity
    infinity = (coupon-mp.expm1(-rate*maturity)*(p-w))/rate
    cdf = lambda v: mp.erfc(-v/mp.sqrt(2))/2
    def bond(at, horizon):
        scale = sigma*mp.sqrt(horizon)
        f = cdf(-at/scale-a*scale)+mp.exp(-2*a*at)*cdf(-at/scale+a*scale)
        g = mp.exp((-a+h)*at)*cdf(-at/scale-h*scale)+mp.exp((-a-h)*at)*cdf(-at/scale+h*scale)
        return w+mp.exp(-rate*horizon)*(p-w)*(1-f)+(recovery/maturity-w)*g
    def equity_flow(u):
        gap, at = x*(1-u), x*u
        flow = delta*boundary*mp.exp(at)-(1-tax)*coupon+bond(at,maturity)-p
        return mp.exp(-(z+a)*gap)*mp.expm1(2*z*gap)*flow
    equity = -x/(z*sigma**2)*mp.quad(equity_flow, [0, 1])
    aggregate = mp.quad(lambda u: 2*maturity*u*bond(x,maturity*u*u) if u else mp.mpf(0), [0, 1])
    return [equity/boundary, 1-aggregate/infinity]
