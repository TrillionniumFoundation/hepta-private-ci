"""Directed interval proof that a valid stationary obstacle can have increasing wall gain."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys

from mpmath import iv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_hx_obstacle_interval"))
from classify import boundary, bounds, normal, ROOT_TWO_PI


@dataclass
class Jet:
    """Value and the first two ordinary derivatives on a single interval."""
    value: object
    dx: object = 0
    dxx: object = 0

    def __add__(self, other):
        y = other if isinstance(other, Jet) else Jet(other)
        return Jet(self.value + y.value, self.dx + y.dx, self.dxx + y.dxx)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.value, -self.dx, -self.dxx)

    def __sub__(self, other):
        return self + (-other)

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        y = other if isinstance(other, Jet) else Jet(other)
        return Jet(self.value * y.value, self.dx * y.value + self.value * y.dx,
                   self.dxx * y.value + 2 * self.dx * y.dx + self.value * y.dxx)

    __rmul__ = __mul__

    def __truediv__(self, constant):
        return self * (1 / constant)


def fn_exp(x):
    value = iv.exp(x.value)
    return Jet(value, value * x.dx, value * (x.dxx + x.dx * x.dx))


def fn_phi(x):
    return fn_exp(x * x * iv.mpf("-0.5")) / ROOT_TWO_PI


def fn_cdf(x):
    # Bound each endpoint with the published integration-of-Taylor-series error.
    cdf = iv.mpf([normal(x.value.a).a, normal(x.value.b).b])
    density = iv.exp(-x.value**2 / 2) / ROOT_TWO_PI
    return Jet(cdf, density * x.dx, density * (x.dxx - x.value * x.dx * x.dx))


def run(panels):
    r, delta, sigma, m, q, tax, alpha, total_c, total_p = map(
        iv.mpf, (".035", ".35", ".12", ".9", ".115", ".085", ".975", "6", "60"))
    rate = iv.mpf(2)
    variance = sigma**2
    mu = r - delta - variance / 2
    a, c, p = mu / variance, total_c / m, total_p / m
    def stationary(k):
        return boundary(delta, m, sigma, alpha, q-r, False,
                        r=r, total_p=total_p, total_c=total_c, tax=tax-k/total_c)
    b = stationary(0)
    # The stationary wall is affine in an additive cost.
    width = iv.mpf(".25")
    static_gain = (stationary(width) - stationary(-width)) / (2 * width)
    recovery = alpha * b / m
    assert p > recovery and c/q > recovery
    s = r + 2 * rate
    z = iv.sqrt(mu**2 + 2 * variance * s) / variance
    zq = iv.sqrt(mu**2 + 2 * variance * q) / variance
    kappa = a + z
    base_curvature = -2*(delta*b-(1-tax)*total_c+recovery-p)/variance
    root_m = iv.sqrt(m)

    def integrand(theta, derivatives):
        sn, cs = iv.sin(theta), iv.cos(theta)
        if derivatives:
            root_t, root_T = Jet(sn,cs,-sn)*root_m, Jet(cs,-sn,-cs)*root_m
        else:
            root_t, root_T = Jet(sn)*root_m, Jet(cs)*root_m
        t, T = root_t*root_t, root_T*root_T
        # A = sqrt(t) times the margin-integrated hit density.
        A = fn_exp(t*(-mu**2/(2*variance))) * (sigma/ROOT_TWO_PI)
        A -= root_t * (z*variance) * fn_exp(t*s) * fn_cdf(root_t*(-z*sigma))
        # Scaled normal derivatives have finite limits at remaining time T=0.
        u, v = root_T*(a*sigma), root_T*(zq*sigma)
        Fx = fn_phi(u)*(-2/sigma) - root_T*(2*a)*fn_cdf(u)
        Gx = root_T*(-a) + root_T*zq*(1-fn_cdf(v)*2) - fn_phi(v)*(2/sigma)
        debt_slope = fn_exp(T*(-q))*(c/q-p)*Fx + Gx*(recovery-c/q)
        # B = sqrt(T) times the linearized debt boundary forcing.
        B = root_T*recovery - debt_slope
        return fn_exp(t*(-q-2*rate))*A*B*(4/variance)

    h = iv.pi / (2*panels)
    integral = iv.mpf(0)
    for j in range(panels):
        midpoint = (j+iv.mpf(".5"))*h
        theta = iv.mpf([(j*h).a, ((j+1)*h).b])
        curvature = integrand(theta, True).dxx
        remainder_radius = (abs(curvature) * h**3 / 24).b
        integral += h*integrand(midpoint, False).value + iv.mpf([-remainder_radius,remainder_radius])
    denominator = base_curvature + integral
    gain = b*kappa/(s*denominator)
    assert denominator > 0 and gain > static_gain, (bounds(gain),bounds(static_gain))
    return {"panels":panels,"wall":bounds(b),"principalSlack":bounds(p-recovery),
            "couponSlack":bounds(c/q-recovery),"denominatorAtTwo":bounds(denominator),
            "staticGain":bounds(static_gain),"gainAtTwo":bounds(gain)}


if __name__ == "__main__":
    print(json.dumps(run(int(sys.argv[1]) if len(sys.argv)>1 else 128), indent=2))
