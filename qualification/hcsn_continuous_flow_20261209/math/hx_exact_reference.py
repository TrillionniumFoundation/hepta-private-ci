#!/usr/bin/env python3
"""Independent scalar reference for the published He--Xiong finite-maturity model.

Source: He and Xiong (2012), Journal of Finance 67(2), 391--430,
https://www.princeton.edu/~wxiong/papers/rollover.pdf, equations (5), (8), (11), (12).

The boundary implementation below uses a rederived killed-resolvent moment
identity; it is not a perpetual-debt replacement of their rollover model.
This is a numerical reference, not a production GPU kernel or a trained network.
"""
from dataclasses import asdict, dataclass, replace
import json
import math
from pathlib import Path
import warnings

import numpy as np
from scipy.integrate import IntegrationWarning, quad
from scipy.special import log_ndtr, ndtr


@dataclass(frozen=True)
class Parameters:
    r: float = 0.05
    delta: float = 0.02
    sigma: float = 0.25
    coupon: float = 6.0
    principal: float = 100.0
    maturity: float = 2.0
    recovery: float = 0.6
    tax: float = 0.25
    liquidity: float = 0.02  # xi * k, an effective discount increment

    def validate(self) -> None:
        vals = asdict(self)
        if not all(math.isfinite(v) for v in vals.values()):
            raise ValueError("non-finite parameter")
        if min(self.r, self.delta, self.sigma, self.maturity) <= 0:
            raise ValueError("r, delta, sigma, maturity must be positive")
        if self.coupon < 0 or self.principal <= 0 or self.liquidity < 0:
            raise ValueError("invalid debt or liquidity parameter")
        if not (0 <= self.tax < 1 and 0 <= self.recovery <= 1):
            raise ValueError("tax or recovery outside its domain")

    @property
    def nu(self) -> float:
        return self.r - self.delta - 0.5 * self.sigma**2

    @property
    def q(self) -> float:
        return self.r + self.liquidity

    @property
    def p(self) -> float:
        return self.principal / self.maturity

    @property
    def c(self) -> float:
        return self.coupon / self.maturity

    @property
    def root_r(self) -> float:
        return math.sqrt(self.nu**2 + 2 * self.r * self.sigma**2)

    @property
    def eta(self) -> float:
        return (self.root_r - self.nu) / self.sigma**2

    @property
    def gamma(self) -> float:
        return (self.root_r + self.nu) / self.sigma**2


def _normal_positive_first_moment(c: float, h: float) -> float:
    """E[(c+hZ)_+]; used at a removable singularity of the CDF integral."""
    z = c / h
    logphi = -0.5 * z * z - 0.5 * math.log(2 * math.pi)
    if z < -10:
        # Mills-ratio asymptotic: phi(z)+z Phi(z) =
        # phi(z) * (1/z^2 - 3/z^4 + 15/z^6 - ...).
        inv = 1.0 / (z * z)
        term, series = inv, inv
        for j in range(1, 20):
            nxt = term * (-(2 * j + 1) * inv)
            if abs(nxt) >= abs(term):
                break
            series += nxt
            term = nxt
            if abs(term) <= abs(series) * 1e-16:
                break
        return h * math.exp(logphi) * series
    return h * (math.exp(logphi) + z * ndtr(z))


def cdf_integral(k: float, c: float, h: float) -> float:
    """Integral_0^inf exp(-k y) Phi((c-y)/h) dy.

    Valid for any real k and h>0. Uses log-CDF and expm1 to avoid subtracting
    underflowed Gaussian tails. At k=0 it uses the exact removable limit.
    The narrow near-zero branch uses a convergent moment expansion, with
    quadrature only for rare severe-tail cancellation in those moments.
    """
    if not (math.isfinite(k) and math.isfinite(c) and h > 0):
        raise ValueError("invalid CDF integral arguments")
    scale = max(h, abs(c), 1.0)
    if k == 0:
        return _normal_positive_first_moment(c, h)
    if abs(k) * scale < 1e-5:
        if c / h < -8:
            # Reference-only fallback; the generic closed form remains exact.
            return quad(lambda y: math.exp(-k * y + log_ndtr((c-y)/h)),
                        0, np.inf, epsabs=1e-14, epsrel=1e-12)[0]
        moments = [ndtr(c/h), _normal_positive_first_moment(c, h)]
        for n in range(2, 8):
            moments.append(c * moments[-1] + (n-1) * h*h * moments[-2])
        return sum((-k)**n / math.factorial(n) * moments[n+1] / (n+1)
                   for n in range(7))
    la = float(log_ndtr(c/h))
    lb = -k*c + 0.5*(k*h)**2 + float(log_ndtr(c/h-k*h))
    if k > 0:
        return math.exp(la) * (-math.expm1(min(0.0, lb-la))) / k
    return math.exp(lb) * (-math.expm1(min(0.0, la-lb))) / (-k)


def cdf_integral_partials(k: float, c: float, h: float) -> tuple[float, float, float]:
    """Exact partials (J_k,J_c,J_h), using quadrature at removable singularities."""
    j = cdf_integral(k,c,h)
    z = c/h
    phi = math.exp(-.5*z*z)/math.sqrt(2*math.pi)
    normal_tilt = math.exp(-k*c+.5*(k*h)**2+log_ndtr(z-k*h))
    jc = normal_tilt
    jh = phi-k*h*normal_tilt
    if abs(k)*max(abs(c),h,1.) < 1e-4:
        jk = -quad(lambda y: y*math.exp(-k*y+log_ndtr((c-y)/h)),
                   0,np.inf,epsabs=1e-13,epsrel=1e-12)[0]
    else:
        jk = ((c-k*h*h)*normal_tilt+h*phi-j)/k
    return jk,jc,jh


@dataclass
class _Dual:
    """Small forward-mode scalar for independently exposing exact boundary JVPs."""
    v: float
    g: np.ndarray

    def other(self, x):
        return x if isinstance(x,_Dual) else _Dual(float(x),np.zeros_like(self.g))

    def __add__(self,x):
        o=self.other(x)
        return _Dual(self.v+o.v,self.g+o.g)
    __radd__=__add__

    def __neg__(self):
        return _Dual(-self.v,-self.g)

    def __sub__(self,x):
        return self+-self.other(x)

    def __rsub__(self,x):
        return self.other(x)+-self

    def __mul__(self,x):
        o=self.other(x)
        return _Dual(self.v*o.v,self.g*o.v+o.g*self.v)
    __rmul__=__mul__

    def __truediv__(self,x):
        o=self.other(x)
        return _Dual(self.v/o.v,(self.g-self.v/o.v*o.g)/o.v)

    def __rtruediv__(self,x):
        return self.other(x)/self

    def sqrt(self):
        root=math.sqrt(self.v)
        return _Dual(root,self.g/(2*root))

    def exp(self):
        value=math.exp(self.v)
        return _Dual(value,value*self.g)

    def expm1(self):
        return _Dual(math.expm1(self.v),math.exp(self.v)*self.g)


def boundary_with_gradient(par: Parameters) -> tuple[float,dict[str,float]]:
    """Full finite-maturity free boundary and all nine parameter derivatives.

    This is differentiation of the explicit quotient and its Gaussian-CDF
    moments; it does not differentiate a numerical root-finding loop.
    """
    par.validate()
    names=list(asdict(par))
    basis=np.eye(len(names))
    v={k:_Dual(getattr(par,k),basis[j]) for j,k in enumerate(names)}
    r,delta,sigma=v['r'],v['delta'],v['sigma']
    m,alpha,tax=v['maturity'],v['recovery'],v['tax']
    q=r+v['liquidity']
    p,c=v['principal']/m,v['coupon']/m
    variance=sigma*sigma
    nu=r-delta-.5*variance
    dr=(nu*nu+2*r*variance).sqrt()
    dq=(nu*nu+2*q*variance).sqrt()
    eta,gamma=(dr-nu)/variance,(dr+nu)/variance
    a,zq=nu/variance,dq/variance
    h=sigma*m.sqrt()
    def j(k,cc,hh):
        partials=cdf_integral_partials(k.v,cc.v,hh.v)
        return _Dual(cdf_integral(k.v,cc.v,hh.v),
                     partials[0]*k.g+partials[1]*cc.g+partials[2]*hh.g)
    fi=j(eta,-nu*m,h)+j(eta+2*a,nu*m,h)
    gi=j(eta+a-zq,-dq*m,h)+j(eta+a+zq,dq*m,h)
    aa=(1-tax)*v['coupon']-(-q*m).expm1()*(p-c/q)
    bb=(-q*m).exp()*(p-c/q)
    boundary_value=(aa/eta+bb*fi+c/q*gi)/(.5*variance*(gamma+1)+alpha/m*gi)
    return boundary_value.v,dict(zip(names,map(float,boundary_value.g)))


def log_first_passage(y: float, t: float, nu: float, sigma: float,
                      discount: float = 0.0) -> float:
    """log E[exp(-discount*T_0) 1{T_0 <= t}] for y+nu*t+sigma*W_t."""
    if y < 0 or t < 0 or sigma <= 0 or discount < 0:
        raise ValueError("invalid first-passage domain")
    if y == 0:
        return 0.0
    if t == 0:
        return -math.inf
    d = math.sqrt(nu*nu + 2*discount*sigma*sigma)
    s = sigma*math.sqrt(t)
    l1 = (-nu+d)*y/(sigma*sigma) + log_ndtr((-y-d*t)/s)
    l2 = (-nu-d)*y/(sigma*sigma) + log_ndtr((-y+d*t)/s)
    return min(0.0, float(np.logaddexp(l1, l2)))


def first_passage(y: float, t: float, nu: float, sigma: float,
                  discount: float = 0.0) -> float:
    return math.exp(log_first_passage(y, t, nu, sigma, discount))


def hitting_density(t: float, y: float, nu: float, sigma: float) -> float:
    if t <= 0:
        return 0.0
    if y <= 0 or sigma <= 0:
        raise ValueError("positive initial margin and volatility required")
    logf = math.log(y/sigma) - .5*math.log(2*math.pi) - 1.5*math.log(t)
    logf -= (y+nu*t)**2/(2*sigma*sigma*t)
    return math.exp(logf)


def boundary_moments(par: Parameters) -> tuple[float, float]:
    par.validate()
    h = par.sigma*math.sqrt(par.maturity)
    a = par.nu/par.sigma**2
    zq = math.sqrt(par.nu**2 + 2*par.q*par.sigma**2)/par.sigma**2
    dq = zq*par.sigma**2
    i_f = (cdf_integral(par.eta, -par.nu*par.maturity, h)
           + cdf_integral(par.eta+2*a, par.nu*par.maturity, h))
    i_g = (cdf_integral(par.eta+a-zq, -dq*par.maturity, h)
           + cdf_integral(par.eta+a+zq, dq*par.maturity, h))
    return i_f, i_g


def boundary(par: Parameters) -> float:
    i_f, i_g = boundary_moments(par)
    a = (1-par.tax)*par.coupon - math.expm1(-par.q*par.maturity)*(par.p-par.c/par.q)
    bb = math.exp(-par.q*par.maturity)*(par.p-par.c/par.q)
    numer = a/par.eta + bb*i_f + par.c/par.q*i_g
    # delta/(eta-1) = sigma^2*(gamma+1)/2 avoids cancellation at small delta.
    denom = .5*par.sigma**2*(par.gamma+1) + par.recovery/par.maturity*i_g
    value = numer/denom
    if not (math.isfinite(value) and value > 0):
        raise ValueError("parameters do not give a positive finite boundary")
    return value


def debt(y: float, t: float, par: Parameters, b: float | None = None) -> float:
    if b is None:
        b = boundary(par)
    if y == 0:
        return par.recovery*b/par.maturity
    lf = log_first_passage(y, t, par.nu, par.sigma)
    survival = -math.expm1(lf)
    g = first_passage(y, t, par.nu, par.sigma, par.q)
    return (par.c/par.q + math.exp(-par.q*t)*(par.p-par.c/par.q)*survival
            + (par.recovery*b/par.maturity-par.c/par.q)*g)


def source(y: float, par: Parameters, b: float) -> float:
    return (par.delta*b*math.exp(y) - (1-par.tax)*par.coupon
            + debt(y, par.maturity, par, b) - par.p)


def _bounded_resolvent(x: float, fun, par: Parameters) -> float:
    """Half-line killed resolvent applied to a bounded function."""
    d, eta, gamma = par.root_r, par.eta, par.gamma
    rate = eta+gamma
    left = quad(lambda y: math.exp(-gamma*(x-y))*(-math.expm1(-rate*y))*fun(y)/d,
                0, x, epsabs=1e-11, epsrel=1e-11)[0]
    right = quad(lambda y: math.exp(-eta*(y-x))*(-math.expm1(-rate*x))*fun(y)/d,
                 x, np.inf, epsabs=1e-11, epsrel=1e-11)[0]
    return left+right


def equity(x: float, par: Parameters, b: float | None = None) -> float:
    """E(b*exp(x)), x>=0, including the full finite-maturity rollover source.

    Boundary b is the endogenous boundary, not an arbitrary trial threshold.
    A local initial-value representation prevents cancellation close to x=0;
    the global killed resolvent prevents a growing homogeneous mode at large x.
    """
    if x < 0:
        raise ValueError("equity reference is defined on x>=0")
    if b is None:
        b = boundary(par)
    if x == 0:
        return 0.0
    if x <= .4:
        return quad(lambda y: -math.exp(-par.gamma*(x-y))
                    * math.expm1((par.eta+par.gamma)*(x-y))
                    * source(y, par, b)/par.root_r,
                    0, x, epsabs=1e-13, epsrel=1e-11)[0]
    a = ((1-par.tax)*par.coupon
         - math.expm1(-par.q*par.maturity)*(par.p-par.c/par.q))
    bb = math.exp(-par.q*par.maturity)*(par.p-par.c/par.q)
    rf = _bounded_resolvent(x, lambda y: first_passage(y, par.maturity, par.nu, par.sigma), par)
    rg = _bounded_resolvent(x, lambda y: first_passage(y, par.maturity, par.nu, par.sigma, par.q), par)
    p = math.exp(-par.gamma*x)
    return (b*(math.exp(x)-p) - a*(-math.expm1(-par.gamma*x))/par.r
            - bb*rf + (par.recovery*b/par.maturity-par.c/par.q)*rg)


def hitting_laplace(s: float, y: float, nu: float, sigma: float) -> float:
    if min(s, y) < 0 or sigma <= 0:
        raise ValueError("invalid Laplace hitting parameters")
    root = math.sqrt(nu*nu+2*sigma*sigma*s)
    beta = (nu+root)/(sigma*sigma)
    if nu < 0 and s > 0:
        beta = 2*s/(root-nu)  # cancellation-free equivalent
    return math.exp(-beta*y)


def renewal_laplace(s: float, initial: float, reset: float, refractory: float,
                    nu: float, sigma: float) -> dict[str, float]:
    """Exact expected event-rate transform and analytic parameter derivatives.

    initial/reset are independent log distances; nu is independent of sigma.
    s>0 is required. Refractory period follows each event and precedes reset.
    """
    if s <= 0 or min(initial, reset) <= 0 or refractory < 0 or sigma <= 0:
        raise ValueError("outside renewal Laplace domain")
    root = math.sqrt(nu*nu+2*sigma*sigma*s)
    beta = (nu+root)/(sigma*sigma) if nu >= 0 else 2*s/(root-nu)
    h0 = math.exp(-beta*initial)
    logk = -s*refractory-beta*reset
    k = math.exp(logk)
    denom = -math.expm1(logk)
    j = h0/denom
    ratio = k/denom
    beta_nu, beta_sigma = beta/root, -sigma*beta*beta/root
    return {
        "value": j,
        "d_initial": -beta*j,
        "d_reset": -beta*ratio*j,
        "d_refractory": -s*ratio*j,
        "d_nu": -beta_nu*(initial+ratio*reset)*j,
        "d_sigma": -beta_sigma*(initial+ratio*reset)*j,
    }


def _central(f, x: float, h: float) -> tuple[float, float]:
    fm, f0, fp = f(x-h), f(x), f(x+h)
    return (fp-fm)/(2*h), (fp-2*f0+fm)/(h*h)


def validate_reference() -> dict:
    """Independent integral/PDE and derivative checks; no training claims."""
    base = Parameters()
    moment_results = []
    for maturity in (.02, .2, 2.0, 10.0, 30.0):
        for liquidity in (0.0, 1e-10, .02, .2):
            par = replace(base, maturity=maturity, liquidity=liquidity)
            fi, gi = boundary_moments(par)
            fq = quad(lambda y: math.exp(-par.eta*y)*first_passage(y, maturity, par.nu, par.sigma),
                      0, np.inf, epsabs=1e-13, epsrel=1e-12)[0]
            gq = quad(lambda y: math.exp(-par.eta*y)*first_passage(y, maturity, par.nu, par.sigma, par.q),
                      0, np.inf, epsabs=1e-13, epsrel=1e-12)[0]
            moment_results.append({"maturity": maturity, "liquidity": liquidity,
                                   "F_abs_error": abs(fi-fq), "G_abs_error": abs(gi-gq)})
    b = boundary(base)
    fi, gi = boundary_moments(base)
    a = ((1-base.tax)*base.coupon
         - math.expm1(-base.q*base.maturity)*(base.p-base.c/base.q))
    bb = math.exp(-base.q*base.maturity)*(base.p-base.c/base.q)
    # Independently integrate the boundary moment, analytically removing the
    # unbounded exp(y) source so infinite-range quadrature cannot overflow.
    other = quad(lambda y: math.exp(-base.eta*y)
                 * (debt(y, base.maturity, base, b)-(1-base.tax)*base.coupon-base.p),
                 0, np.inf, epsabs=1e-11, epsrel=1e-11)[0]
    boundary_moment = base.delta*b/(base.eta-1)+other
    pdes = []
    for x in (.005, .02, .1, .3, .6, 1.0, 2.0, 5.0):
        h = min(1e-4, x*.01)
        ey, eyy = _central(lambda xx: equity(xx, base, b), x, h)
        e = equity(x, base, b)
        residual = base.r*e-base.nu*ey-.5*base.sigma**2*eyy-source(x, base, b)
        t = .7
        dy, dyy = _central(lambda xx: debt(xx, t, base, b), x, h)
        dt = (debt(x,t+1e-4,base,b)-debt(x,t-1e-4,base,b))/2e-4
        dr = base.q*debt(x,t,base,b)-base.c+dt-base.nu*dy-.5*base.sigma**2*dyy
        pdes.append({"log_margin": x, "equity": e, "equity_pde_abs": abs(residual),
                     "debt_pde_abs": abs(dr)})
    near = []
    for x in (1e-2, 1e-4, 1e-6, 1e-8):
        e = equity(x, base, b)
        near.append({"log_margin": x, "equity": e, "equity_over_margin": e/x,
                     "quadratic_coefficient": e/x**2})
    coeff_expected = -source(0, base, b)/base.sigma**2
    analytic_boundary, analytic_boundary_gradient = boundary_with_gradient(base)
    boundary_grad = []
    for key in ("r", "delta", "sigma", "coupon", "principal", "maturity", "recovery", "tax", "liquidity"):
        v = getattr(base,key)
        estimates = []
        for multiplier in (1.0, .5):
            h = max(abs(v), .01)*1e-4*multiplier
            estimates.append((boundary(replace(base, **{key:v+h}))
                              -boundary(replace(base, **{key:v-h})))/(2*h))
        boundary_grad.append({"parameter":key,"derivative":estimates[-1],
                              "analytic":analytic_boundary_gradient[key],
                              "analytic_fd_rel_error":abs(estimates[-1]-analytic_boundary_gradient[key])/(1+abs(analytic_boundary_gradient[key])),
                              "step_halving_abs_diff":abs(estimates[0]-estimates[1])})
    renewal_args = dict(s=.7, initial=.9, reset=.6, refractory=.2, nu=-.3, sigma=.4)
    analytic = renewal_laplace(**renewal_args)
    derivatives = []
    for key in ("initial","reset","refractory","nu","sigma"):
        h = 1e-5
        plus, minus = dict(renewal_args), dict(renewal_args)
        plus[key] += h
        minus[key] -= h
        fd = (renewal_laplace(**plus)["value"]-renewal_laplace(**minus)["value"])/(2*h)
        derivatives.append({"parameter":key,"analytic":analytic["d_"+key],
                            "finite_difference":fd,"abs_error":abs(fd-analytic["d_"+key])})
    first_passage_checks=[]
    for nu in (-.5, 0, .5):
        for y in (1e-5,.1,1.,10.):
            for discount in (0.,.2):
                t=2.
                closed=first_passage(y,t,nu,.4,discount)
                # Integrate in log-time so a narrow near-zero hitting peak is retained.
                # At positive y the lower tail is superexponentially small.
                zmin=min(-35.,2*math.log(y/.4)-15.)
                integ=quad(lambda z: math.exp(-discount*math.exp(z))*hitting_density(math.exp(z),y,nu,.4)*math.exp(z),
                           zmin, math.log(t), epsabs=2e-12,epsrel=2e-11,limit=200)[0]
                first_passage_checks.append({"nu":nu,"margin":y,"q":discount,
                                             "cdf":closed,"density_integral_abs_error":abs(closed-integ)})
    limits=[]
    for y in (0.,1e-12,1e-8,.1,10.,100.,1000.):
        limits.append({"margin":y,"F":first_passage(y,base.maturity,base.nu,base.sigma),
                       "G":first_passage(y,base.maturity,base.nu,base.sigma,base.q)})
    report={"parameters":asdict(base),"endogenous_boundary":b,
            "moment_checks":moment_results,
            "max_moment_abs_error":max(max(r["F_abs_error"],r["G_abs_error"]) for r in moment_results),
            "independent_smooth_pasting_moment":boundary_moment,
            "value_matching_equity":equity(0.,base,b),
            "value_matching_debt":debt(0.,base.maturity,base,b),
            "near_boundary":near,"expected_quadratic_coefficient":coeff_expected,
            "pde_checks":pdes,"boundary_derivative_checks":boundary_grad,
            "renewal_analytic_gradient_checks":derivatives,
            "first_passage_density_checks":first_passage_checks,
            "extreme_margin_checks":limits,
            "liquidity_boundary_curve":[{"liquidity":l,"boundary":boundary(replace(base,liquidity=l))}
                                          for l in (0.,.01,.02,.05,.1,.2)]}
    assert report["max_moment_abs_error"] < 2e-10
    assert abs(boundary_moment) < 2e-8
    assert max(v["equity_pde_abs"]/(1+v["equity"]) for v in pdes) < 5e-6
    assert max(v["debt_pde_abs"] for v in pdes) < 2e-5
    assert max(v["abs_error"] for v in derivatives) < 1e-8
    assert abs(analytic_boundary-b) < 1e-10
    assert max(v["analytic_fd_rel_error"] for v in boundary_grad) < 2e-7
    assert max(v["density_integral_abs_error"] for v in first_passage_checks) < 1e-8
    assert all(0 <= v["G"] <= v["F"] <= 1 for v in limits)
    return report


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("error", IntegrationWarning)
        result=validate_reference()
    target=Path(__file__).with_name("hx_exact_reference_results.json")
    target.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"boundary":result["endogenous_boundary"],
                      "max_moment_abs_error":result["max_moment_abs_error"],
                      "smooth_pasting_moment":result["independent_smooth_pasting_moment"],
                      "result":str(target)},indent=2))
