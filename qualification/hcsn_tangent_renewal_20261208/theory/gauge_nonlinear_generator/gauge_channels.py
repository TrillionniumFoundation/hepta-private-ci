"""A bounded, nonlinear Doob/gauge generator with elementary frozen channels.

Each alpha is fixed in time.  The provided derivatives hold D,r,c,ell,L,a,d
fixed and vary alpha, the boundary b, or the physical evaluation site y.
Finite representable arithmetic is required in addition to the mathematical
admissibility conditions; unsupported floating-point ranges raise explicitly.
"""
from dataclasses import dataclass
from functools import wraps
import math

import numpy as np
from scipy.optimize import brentq


def _finite_tree(value):
    if isinstance(value, dict):
        return all(_finite_tree(v) for v in value.values())
    return bool(np.all(np.isfinite(value)))


def _arithmetic_checked(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
                result = fn(*args, **kwargs)
        except (FloatingPointError, OverflowError, ZeroDivisionError) as exc:
            raise ArithmeticError('The requested parameters exceed the supported floating-point domain.') from exc
        if not _finite_tree(result):
            raise ArithmeticError('A nonfinite channel or derivative was produced.')
        return result
    return wrapped


def _entire_h_s(alpha, z):
    """H=cosh(sqrt(alpha) z), S=sinh(sqrt(alpha) z)/sqrt(alpha).

The negative-alpha versions are real cos and sin.  The common entire series
handles alpha=0 and its derivative without differentiating a sqrt branch.
"""
    z = np.asarray(z, dtype=float)
    zz = alpha*z*z
    small = np.abs(zz) <= .5
    H = np.empty_like(z)
    S = np.empty_like(z)
    Sa = np.empty_like(z)
    if np.any(small):
        zs = z[small]
        t = zz[small]
        h = np.ones_like(zs)
        s = np.ones_like(zs)
        sa = np.zeros_like(zs)
        for n in range(1, 15):
            h += t**n / float(math.factorial(2*n))
            s += t**n / float(math.factorial(2*n+1))
            sa += n*t**(n-1) / float(math.factorial(2*n+1))
        H[small] = h
        S[small] = zs*s
        Sa[small] = zs**3*sa
    if np.any(~small):
        zl = z[~small]
        k = math.sqrt(abs(alpha))
        if alpha > 0:
            hl = np.cosh(k*zl)
            sl = np.sinh(k*zl)/k
        else:
            hl = np.cos(k*zl)
            sl = np.sin(k*zl)/k
        H[~small] = hl
        S[~small] = sl
        Sa[~small] = (zl*hl-sl)/(2*alpha)
    return H, S, Sa


@dataclass(frozen=True)
class Parameters:
    D: float = 1.
    r: float = .3
    c: float = 2.
    ell: float = -2.
    L: float = 1.
    a: float = .9
    d: float = 1.755
    alpha: float = 0.

    def validate(self):
        if not np.all(np.isfinite(np.asarray(list(self.__dict__.values()), dtype=float))):
            raise ValueError('All model parameters must be finite scalars.')
        if min(self.D, self.r, self.d) <= 0 or not self.ell < self.a < self.L:
            raise ValueError('Require D,r,d>0 and ell<a<L.')
        if not abs(2*self.D*self.alpha) < self.r:
            raise ValueError('The declared value theorem requires |2 D alpha|<r.')
        if self.alpha < 0 and not math.sqrt(-self.alpha)*(self.L-self.ell) < math.pi/2:
            raise ValueError('The cosine gauge must stay strictly positive on the whole [ell,L].')
        k2 = self.r/self.D+self.alpha
        if not np.isfinite(k2) or k2 <= 0:
            raise ArithmeticError('The positive rate r/D+alpha is not representable.')
        H, _, _ = _entire_h_s(self.alpha, np.asarray([self.L-self.ell, 0.]))
        if not np.all(np.isfinite(H)) or np.any(H <= 0):
            raise ArithmeticError('The positive finite gauge is not representable.')


def _boundary(boundary, p):
    p.validate()
    b = float(boundary)
    if not np.isfinite(b) or not p.ell < b < p.a:
        raise ValueError('Require a finite physical threshold ell<b<a.')
    return b


def _gauge(y, p):
    z = p.L-np.asarray(y, dtype=float)
    H, S, Sa = _entire_h_s(p.alpha, z)
    if np.any(H <= 0):
        raise ArithmeticError('The evaluated gauge is not strictly positive.')
    Hy = -p.alpha*S
    Ha = z*S/2
    Hya = -(S+z*H)/2
    log_y = Hy/H
    rho = Ha/H
    log_ya = Hya/H-log_y*rho
    mu = 2*p.D*log_y
    muy = 2*p.D*(p.alpha-log_y**2)
    muyy = -4*p.D*log_y*(p.alpha-log_y**2)
    mua = 2*p.D*log_ya
    muya = 2*p.D*(1-2*log_y*log_ya)
    return dict(H=H, S=S, Sa=Sa, Hy=Hy, Halpha=Ha, Hyalpha=Hya,
                rho=rho, log_y=log_y, log_yalpha=log_ya,
                mu=mu, muy=muy, muyy=muyy, mualpha=mua, muyalpha=muya)


@_arithmetic_checked
def gauge(physical_y, p=Parameters()):
    p.validate()
    y = np.asarray(physical_y, dtype=float)
    if not np.all(np.isfinite(y)) or np.any(y < p.ell) or np.any(y > p.L):
        raise ValueError('Gauge evaluation sites must lie in [ell,L].')
    return _gauge(y, p)


def _basis(y, p):
    y = np.asarray(y, dtype=float)
    z = p.L-y
    G = _gauge(y, p)
    H, a, rho, aa = G['H'], G['log_y'], G['rho'], G['log_yalpha']
    k = math.sqrt(p.r/p.D+p.alpha)
    M, V = np.cosh(k*z), np.sinh(k*z)
    Ma, Va = z*V/(2*k), z*M/(2*k)
    q, v = M/H, V/H
    qy, vy = (-k*V-M*a)/H, (-k*M-V*a)/H
    qa, va = Ma/H-q*rho, Va/H-v*rho
    qya = (-V/(2*k)-z*M/2-Ma*a-M*aa)/H-qy*rho
    vya = (-M/(2*k)-z*V/2-Va*a-V*aa)/H-vy*rho
    common = k*k-p.alpha+2*a*a
    qyy, vyy = common*q+2*a*k*v, common*v+2*a*k*q
    P = (y-p.c)/p.r+G['mu']/p.r**2
    Py = 1/p.r+G['muy']/p.r**2
    Pyy = G['muyy']/p.r**2
    Pa, Pya = G['mualpha']/p.r**2, G['muyalpha']/p.r**2
    return dict(q=q, v=v, qy=qy, vy=vy, qyy=qyy, vyy=vyy,
                qalpha=qa, valpha=va, qyalpha=qya, vyalpha=vya,
                P=P, Py=Py, Pyy=Pyy, Palpha=Pa, Pyalpha=Pya, **G)


def _family(boundary, p):
    b = _boundary(boundary, p)
    k = math.sqrt(p.r/p.D+p.alpha)
    bb = _basis(np.asarray(b), p)
    if not float(bb['qy']) < 0:
        raise ArithmeticError('The strictly negative q derivative is unresolved in float64.')
    B = (p.r+2*p.D*p.alpha)/(p.r**2*k)
    Ba = 2*p.D/(p.r**2*k)-B/(2*k*k)
    A = -(bb['Py']+B*bb['vy'])/bb['qy']
    Aa = -(bb['Pyalpha']+Ba*bb['vy']+B*bb['vyalpha']+A*bb['qyalpha'])/bb['qy']
    Ubb = bb['Pyy']+A*bb['qyy']+B*bb['vyy']
    Ab = -Ubb/bb['qy']
    if not float(Ubb) > 0 or not float(Ab) > 0:
        raise ArithmeticError('The positive smooth-fit curvature is unresolved in float64.')
    return b, dict(A=A, B=B, Aalpha=Aa, Balpha=Ba, Ab=Ab, Uyy_at_b=Ubb)


def _value(basis, family):
    A, B = family['A'], family['B']
    U = basis['P']+A*basis['q']+B*basis['v']
    Uy = basis['Py']+A*basis['qy']+B*basis['vy']
    Uyy = basis['Pyy']+A*basis['qyy']+B*basis['vyy']
    Ua = (basis['Palpha']+family['Aalpha']*basis['q']+A*basis['qalpha']
          +family['Balpha']*basis['v']+B*basis['valpha'])
    return U, Uy, Uyy, Ua


def _mean_rate(b, p):
    zz = np.asarray([p.L-b, p.L-p.a])
    H, S, Sa = _entire_h_s(p.alpha, zz)
    Ha = zz*S/2
    primitive = zz*S/H
    primitive_a = zz*(Sa/H-S*Ha/H**2)
    mean = (primitive[0]-primitive[1])/(2*p.D)
    mean_a = (primitive_a[0]-primitive_a[1])/(2*p.D)
    sb = S[0]/H[0]
    mean_b = -(sb+zz[0]*(1-p.alpha*sb*sb))/(2*p.D)
    if not mean > 0:
        raise ArithmeticError('The strictly positive first-passage mean is unresolved.')
    rate = 1/(p.d+mean)
    return dict(mean_hit=mean, rate=rate, mean_hit_alpha=mean_a,
                rate_alpha=-rate*rate*mean_a, mean_hit_b=mean_b,
                rate_b=-rate*rate*mean_b)


@_arithmetic_checked
def evaluate(boundary, physical_y, p=Parameters()):
    """Frozen U,C,h,N with complete partial derivatives in b, alpha and y.

    b is scalar; physical_y may be any array of sites in [b,L].  Both the b and
    alpha family derivatives recompile K(b,alpha).  They do not hold K fixed.
    """
    b, family = _family(boundary, p)
    y = np.asarray(physical_y, dtype=float)
    if not np.all(np.isfinite(y)) or np.any(y < b) or np.any(y > p.L):
        raise ValueError('Physical sites must lie in [b,L].')
    by, bb, ba = _basis(y, p), _basis(np.asarray(b), p), _basis(np.asarray(p.a), p)
    U, Uy, Uyy, Ualpha = _value(by, family)
    Ub, _, _, Ubalpha = _value(bb, family)
    Ua, _, _, Uaalpha = _value(ba, family)
    s = math.exp(-p.r*p.d)
    den = bb['q']-s*ba['q']
    den_a = bb['qalpha']-s*ba['qalpha']
    if not den > 0:
        raise ArithmeticError('The positive renewal denominator is unresolved.')
    h = by['q']/bb['q']
    N = by['q']/den
    K = s*Ua-Ub
    Ab = family['Ab']
    mr = _mean_rate(b, p)
    db = dict(U=Ab*by['q'], C=Ab*(by['q']-bb['q']),
              h=-h*bb['qy']/bb['q'], N=-N*bb['qy']/den,
              K=-Ab*den, mean_hit=mr['mean_hit_b'], rate=mr['rate_b'])
    da = dict(U=Ualpha, C=Ualpha-Ubalpha,
              h=by['qalpha']/bb['q']-h*bb['qalpha']/bb['q'],
              N=by['qalpha']/den-N*den_a/den,
              K=s*Uaalpha-Ubalpha,
              mean_hit=mr['mean_hit_alpha'], rate=mr['rate_alpha'])
    dy = dict(U=Uy, C=Uy, h=by['qy']/bb['q'], N=by['qy']/den)
    dyy = dict(U=Uyy, C=Uyy, h=by['qyy']/bb['q'], N=by['qyy']/den)
    return dict(U=U, C=U-Ub, h=h, N=N, K=K, U_at_b=Ub, U_at_a=Ua,
                q=by['q'], renewal_denominator=den, **family,
                mean_hit=mr['mean_hit'], rate=mr['rate'],
                db=db, dalpha=da, dy=dy, dyy=dyy)


@_arithmetic_checked
def evaluate_ale(boundary, reference_x, p=Parameters()):
    b = _boundary(boundary, p)
    x = np.asarray(reference_x, dtype=float)
    if not np.all(np.isfinite(x)) or np.any(x < 0) or np.any(x > 1):
        raise ValueError('Reference sites must lie in [0,1].')
    y = (1-x)*b+x*p.L
    result = evaluate(b, y, p)
    result['db_ale'] = {name: result['db'][name]+(1-x)*result['dy'][name]
                        for name in ['U', 'C', 'h', 'N']}
    result['physical_y'] = y
    return result


@_arithmetic_checked
def compile_boundary(boundary, p=Parameters(), require_positive_cost=True):
    b = _boundary(boundary, p)
    e = evaluate(b, np.asarray(b), p)
    if require_positive_cost and not e['K'] > 0:
        raise ValueError('The target boundary yields a nonpositive intervention cost.')
    return dict(K=e['K'], K_b=e['db']['K'], K_alpha=e['dalpha']['K'],
                boundary_cost_derivative=1/e['db']['K'],
                boundary_alpha_at_fixed_cost=-e['dalpha']['K']/e['db']['K'])


def solve_boundary_for_cost(cost, bracket, p=Parameters()):
    p.validate()
    if not np.isfinite(cost) or cost <= 0:
        raise ValueError('Require a positive finite cost.')
    if len(bracket) != 2 or not np.all(np.isfinite(bracket)) or not p.ell < bracket[0] < bracket[1] < p.a:
        raise ValueError('The inversion bracket must satisfy ell<left<right<a.')
    fun = lambda b: float(compile_boundary(b, p, False)['K'])-cost
    left, right = fun(bracket[0]), fun(bracket[1])
    if np.signbit(left) == np.signbit(right) and left != 0 and right != 0:
        raise ValueError('The cost is not bracketed.')
    return brentq(fun, *bracket, xtol=5e-14, rtol=1e-13)


@_arithmetic_checked
def stationary_density(boundary, physical_y, p=Parameters()):
    b = _boundary(boundary, p)
    y = np.asarray(physical_y, dtype=float)
    if not np.all(np.isfinite(y)) or np.any(y < b) or np.any(y > p.L):
        raise ValueError('Stationary density sites must lie in [b,L].')
    z_end = p.L-np.minimum(y, p.a)
    Hb, Sb, _ = _entire_h_s(p.alpha, np.asarray(p.L-b))
    He, Se, _ = _entire_h_s(p.alpha, z_end)
    Hy, _, _ = _entire_h_s(p.alpha, p.L-y)
    integral = Sb/Hb-Se/He
    rate = _mean_rate(b, p)['rate']
    return rate/p.D*Hy*Hy*integral


@_arithmetic_checked
def physical_kernel_factor(t, s, b_t, b_s, p=Parameters()):
    """Multiplier of the reflected heat flux Volterra kernel, with alpha JVP."""
    p.validate()
    t, s = np.broadcast_arrays(np.asarray(t, dtype=float), np.asarray(s, dtype=float))
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(s)) or np.any(s < 0) or np.any(t <= s):
        raise ValueError('Kernel times must satisfy 0<=s<t.')
    bt, bs = np.broadcast_arrays(np.asarray(b_t, dtype=float), np.asarray(b_s, dtype=float))
    if (not np.all(np.isfinite(bt)) or not np.all(np.isfinite(bs)) or
            np.any(bt <= p.ell) or np.any(bt >= p.a) or np.any(bs <= p.ell) or np.any(bs >= p.a)):
        raise ValueError('Both physical boundaries must lie strictly in (ell,a).')
    gt, gs = _gauge(bt, p), _gauge(bs, p)
    value = gt['H']/gs['H']*np.exp(-p.D*p.alpha*(t-s))
    return dict(value=value, dalpha=value*(gt['rho']-gs['rho']-p.D*(t-s)),
                db_t=value*gt['log_y'], db_s=-value*gs['log_y'])
