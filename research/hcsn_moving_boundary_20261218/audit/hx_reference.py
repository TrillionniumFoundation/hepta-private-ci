"""Independent numerical reference for He--Xiong, JF 2012, Eqs. 8, 11, 12.

This is a research reference, not a neural network or a production kernel.
Uses scipy quadrature as an independent check of the analytical barrier.
"""

from dataclasses import dataclass, replace, asdict
import json
import argparse
import math
from pathlib import Path
import numpy as np
from scipy.special import erfcx, log_ndtr, ndtr
from scipy.integrate import quad
from scipy.optimize import brentq

LOG_HALF = math.log(0.5)
LOG_2PI_HALF = 0.5 * math.log(2 * math.pi)


@dataclass(frozen=True)
class HX:
    r: float = 0.08
    delta: float = 0.02
    sigma: float = 0.23
    tax: float = 0.27
    recovery: float = 0.60
    coupon: float = 6.39
    principal: float = 61.68
    maturity: float = 1.0
    liquidity: float = 0.01

    def validate(self):
        vals = asdict(self)
        if not all(math.isfinite(x) for x in vals.values()):
            raise ValueError("parameters must be finite")
        if (
            min(
                self.r,
                self.delta,
                self.sigma,
                self.coupon,
                self.principal,
                self.maturity,
            )
            <= 0
        ):
            raise ValueError(
                "r, delta, sigma, coupon, principal, maturity must be positive"
            )
        if not (0 <= self.tax < 1 and 0 <= self.recovery <= 1 and self.liquidity >= 0):
            raise ValueError("tax/recovery/liquidity outside admissible domain")

    @property
    def nu(self):
        return self.r - self.delta - 0.5 * self.sigma**2

    @property
    def R(self):
        return self.r + self.liquidity

    @property
    def p(self):
        return self.principal / self.maturity

    @property
    def c(self):
        return self.coupon / self.maturity

    def roots(self):
        ss = self.sigma**2
        q = math.hypot(self.nu, math.sqrt(2 * self.r) * self.sigma)
        eta = 2 * self.r / (q + self.nu) if self.nu >= 0 else (q - self.nu) / ss
        gamma = (q + self.nu) / ss if self.nu >= 0 else 2 * self.r / (q - self.nu)
        return eta, gamma, q / ss, q


def first_passage_log(v, t, nu, sigma, discount=0.0):
    """log E[e^-discount*tau 1{tau<=t}] for log-state v>0.

    Stable also for negative log drift: erfcx removes large exponential/CDF
    cancellation. v==0 is immediate absorption, t==0 means no hit for v>0.
    """
    if not (
        math.isfinite(v)
        and math.isfinite(t)
        and math.isfinite(nu)
        and math.isfinite(sigma)
        and math.isfinite(discount)
    ):
        raise ValueError("nonfinite first-passage input")
    if v < 0 or t < 0 or sigma <= 0 or discount < 0:
        raise ValueError("outside first-passage domain")
    if v == 0:
        return 0.0
    if t == 0:
        return -math.inf
    st = sigma * math.sqrt(t)
    q = math.hypot(nu, math.sqrt(2 * discount) * sigma)
    k = -0.5 * ((v + nu * t) / st) ** 2 - discount * t
    wplus = (v + q * t) / st
    first = k + LOG_HALF + math.log(erfcx(wplus / math.sqrt(2)))
    if v >= q * t:
        wminus = (v - q * t) / st
        second = k + LOG_HALF + math.log(erfcx(wminus / math.sqrt(2)))
    else:
        rate = (
            (q + nu) / sigma**2
            if nu >= 0
            else (2 * discount / (q - nu) if discount > 0 else 0.0)
        )
        second = -rate * v + float(log_ndtr((q * t - v) / st))
    result = float(np.logaddexp(first, second))
    if result > 1e-12:
        raise ArithmeticError(f"first-passage mass exceeds one: log={result}")
    return min(result, 0.0)


def FG(v, t, prm):
    return tuple(
        math.exp(first_passage_log(v, t, prm.nu, prm.sigma, R)) for R in (0.0, prm.R)
    )


def B_divided(z, x, s, denominator=None, exponent_difference=None):
    """[Phi(xs)-exp((z*z-x*x)*s*s/2) Phi(-zs)] / (z+x).

    denominator may be computed via a rationalized root identity. A third-
    order numerator Taylor expansion handles the removable x=-z singularity
    without perturbing any physical parameter.
    """
    h = z + x if denominator is None else denominator
    y = z * s
    cdf = float(ndtr(-y))
    density = math.exp(-0.5 * y * y - LOG_2PI_HALF)
    scale = max(s, abs(z * s * s), 1.0)
    if abs(h) * scale < 1e-5:
        n1 = s * density - z * s * s * cdf
        n2 = z * s**3 * density - (z * z * s**4 - s * s) * cdf
        n3 = (z * z * s**5 - s**3) * density - (z**3 * s**6 - 3 * z * s**4) * cdf
        return n1 + h * n2 / 2 + h * h * n3 / 6
    la = float(log_ndtr(x * s))
    lb = -0.5 * (x * s) ** 2 + LOG_HALF + math.log(erfcx(y / math.sqrt(2)))
    # Exact exponent identities avoid cancellation when |a|,z are large.
    if exponent_difference is not None:
        lb = exponent_difference + float(log_ndtr(-y))
    if la == lb:
        return 0.0
    if la > lb:
        numerator = math.exp(la) * -math.expm1(lb - la)
    else:
        numerator = -math.exp(lb) * -math.expm1(la - lb)
    value = numerator / h
    if value < -1e-12:
        raise ArithmeticError(f"negative B integral: {value}")
    return max(value, 0.0)


def laplace_integrals(prm):
    prm.validate()
    eta, gamma, z, q = prm.roots()
    ss = prm.sigma**2
    a = prm.nu / ss
    qR = math.hypot(prm.nu, math.sqrt(2 * prm.R) * prm.sigma)
    zR = qR / ss
    s = prm.sigma * math.sqrt(prm.maturity)
    IF = B_divided(z, -a, s, eta, prm.r * prm.maturity) + B_divided(
        z, a, s, gamma, prm.r * prm.maturity
    )
    # (q-qR)/sigma^2 = -2*liquidity/(q+qR), including exact zero.
    hm = -2 * prm.liquidity / (q + qR)
    hp = (q + qR) / ss
    IG = B_divided(z, -zR, s, hm, -prm.liquidity * prm.maturity) + B_divided(
        z, zR, s, hp, -prm.liquidity * prm.maturity
    )
    return IF, IG


def laplace_integrals_quad(prm):
    eta = prm.roots()[0]
    # Integrate in a scaled coordinate so even a narrow boundary layer
    # remains visible when sigma or maturity is small.
    brownian_scale = prm.sigma * math.sqrt(prm.maturity)
    if prm.nu > 0:
        scale = min(brownian_scale, prm.sigma**2 / (2 * prm.nu))
    else:
        scale = max(brownian_scale, -prm.nu * prm.maturity)
    scale = max(scale, 1e-300)

    def term(t, R):
        if t == 0:
            return 1.0
        v = scale * t
        return math.exp(
            -eta * v + first_passage_log(v, prm.maturity, prm.nu, prm.sigma, R)
        )

    return tuple(
        scale
        * quad(term, 0.0, np.inf, args=(R,), epsabs=1e-12, epsrel=3e-11, limit=200)[0]
        for R in (0.0, prm.R)
    )


def barrier_parts(prm, quadrature=False):
    prm.validate()
    eta, gamma, _, _ = prm.roots()
    IF, IG = laplace_integrals_quad(prm) if quadrature else laplace_integrals(prm)
    d = math.exp(-prm.R * prm.maturity)
    k0 = (1 - prm.tax) * prm.coupon - math.expm1(-prm.R * prm.maturity) * (
        prm.p - prm.c / prm.R
    )
    numerator = k0 / eta + d * (prm.p - prm.c / prm.R) * IF + prm.c / prm.R * IG
    # delta/(eta-1) = .5 sigma^2 (gamma+1); avoids eta near 1 cancellation.
    denominator = 0.5 * prm.sigma**2 * (gamma + 1) + prm.recovery / prm.maturity * IG
    return numerator, denominator, IF, IG


def barrier(prm, quadrature=False):
    n, d, _, _ = barrier_parts(prm, quadrature)
    if n <= 0 or d <= 0:
        raise ValueError("no positive interior barrier in this parameter regime")
    return n / d


def debt(v, tau, b, prm):
    F, G = FG(v, tau, prm)
    return (
        prm.c / prm.R
        + math.exp(-prm.R * tau) * (prm.p - prm.c / prm.R) * (1 - F)
        + (prm.recovery * b / prm.maturity - prm.c / prm.R) * G
    )


def equity(v, prm, b=None):
    """Killed resolvent integral, independent of the paper's A7 expression.

    Analytically extracts constant and exp(v) sources to avoid overflow.
    """
    if v < 0:
        raise ValueError("equity continuation formula requires v>=0")
    if b is None:
        b = barrier(prm)
    if v == 0:
        return 0.0
    eta, gamma, z, _ = prm.roots()
    ss = prm.sigma**2
    disc = math.exp(-prm.R * prm.maturity)
    k0 = (1 - prm.tax) * prm.coupon - math.expm1(-prm.R * prm.maturity) * (
        prm.p - prm.c / prm.R
    )

    def h(s):
        F, G = FG(s, prm.maturity, prm)
        return (
            -disc * (prm.p - prm.c / prm.R) * F
            + (prm.recovery * b / prm.maturity - prm.c / prm.R) * G
        )

    # Exact killed resolvents of delta*b*exp(v) and -k0.
    simple = b * (math.expm1(v) - math.expm1(-gamma * v)) + k0 / prm.r * math.expm1(
        -gamma * v
    )
    left = quad(
        lambda t: (math.exp(-gamma * (v - t)) - math.exp(-gamma * v - eta * t)) * h(t),
        0,
        v,
        epsabs=2e-10,
        epsrel=2e-10,
        limit=150,
    )[0]
    right = (
        -math.expm1(-(eta + gamma) * v)
        * quad(
            lambda t: math.exp(-eta * t) * h(v + t),
            0,
            np.inf,
            epsabs=2e-10,
            epsrel=2e-10,
            limit=150,
        )[0]
    )
    return simple + (left + right) / (ss * z)


def yield_rate(v, tau, b, prm):
    price = debt(v, tau, b, prm)

    def residual(y):
        coupon_value = prm.c * tau if y == 0 else prm.c * -math.expm1(-y * tau) / y
        return coupon_value + prm.p * math.exp(-y * tau) - price

    return brentq(residual, 0, 100, xtol=1e-13)


def report():
    p = HX()
    rows = []
    for name, prm in [
        ("published_table_I", p),
        ("published_table_I_xi2", replace(p, liquidity=0.02)),
        ("liquid_limit", replace(p, liquidity=0)),
        ("tiny_liquidity", replace(p, liquidity=1e-12)),
        ("r_equals_delta", replace(p, delta=p.r)),
        ("sigma_1e-3", replace(p, sigma=1e-3)),
        ("sigma_1e-6", replace(p, sigma=1e-6)),
        ("maturity_1e-6", replace(p, maturity=1e-6)),
        ("negative_log_drift", replace(p, delta=0.2)),
    ]:
        b = barrier(prm)
        bq = barrier(prm, quadrature=True)
        IF, IG = laplace_integrals(prm)
        IFq, IGq = laplace_integrals_quad(prm)
        row = dict(
            name=name,
            parameters=asdict(prm),
            barrier=b,
            barrier_quadrature=bq,
            barrier_relative_error=abs(b - bq) / b,
            IF=IF,
            IG=IG,
            IF_quad=IFq,
            IG_quad=IGq,
        )
        if name in (
            "published_table_I",
            "published_table_I_xi2",
            "liquid_limit",
            "r_equals_delta",
        ):
            v = math.log(100 / b)
            y = yield_rate(v, prm.maturity, b, prm)
            row.update(
                debt=debt(v, prm.maturity, b, prm),
                equity=equity(v, prm),
                credit_spread_bps=(y - prm.r) * 1e4,
                equity_boundary=equity(0, prm),
                equity_near_boundary=equity(1e-4, prm),
            )
        rows.append(row)
    stress = []
    for nu in (-0.5, -0.03, 0, 0.03, 0.5):
        for sigma in (1e-6, 1e-3, 0.23, 2):
            for t in (1e-8, 1e-3, 1, 100):
                for v in (0, 1e-10, 1e-3, 0.5, 5, 100):
                    lf = first_passage_log(v, t, nu, sigma, 0)
                    lg = first_passage_log(v, t, nu, sigma, 0.08)
                    if not (lg <= lf + 1e-10 and lf <= 1e-12 and lg <= 1e-12):
                        stress.append(
                            dict(nu=nu, sigma=sigma, t=t, v=v, logF=lf, logG=lg)
                        )
    return dict(
        source="He & Xiong (2012), JF, DOI 10.1111/j.1540-6261.2012.01721.x",
        source_url="https://www.princeton.edu/~wxiong/papers/rollover.pdf",
        rows=rows,
        stress_cases=5 * 4 * 4 * 6,
        mass_order_failures=stress,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("preserve prior evidence; choose a fresh output path")
    results = report()
    target = args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(results, indent=2) + "\n")
    print(
        json.dumps(
            dict(
                result_file=str(target),
                rows=[
                    {k: v for k, v in row.items() if k != "parameters"}
                    for row in results["rows"]
                ],
                stress_cases=results["stress_cases"],
                mass_order_failures=results["mass_order_failures"],
            ),
            indent=2,
        )
    )
