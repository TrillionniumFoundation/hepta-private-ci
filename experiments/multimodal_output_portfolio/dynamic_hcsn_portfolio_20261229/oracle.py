"""Two-stage HCSN service control with deadline risk and later information.

This reference optimizes a fixed, declared scalar feature loss. The four
physical renewal flows, initial states and readouts are frozen. Service is a
logical clock budget, not measured FLOPs, latency, money or energy.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.optimize import brentq


@dataclass(frozen=True)
class Profile:
    budget: float = 1.0
    hazard: float = 0.25
    eta: float = 2.0

    def __post_init__(self):
        for name in ("budget", "hazard", "eta"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite scalar")
        if not .25 <= self.budget <= 2:
            raise ValueError("qualified service budget range is [0.25,2]")
        if not 0 <= self.hazard <= 1 or not 0 <= self.eta <= 32:
            raise ValueError("hazard must be in [0,1] and eta in [0,32]")

    @property
    def alpha(self):
        return 51*self.budget/160


def normalized_output(fraction, profile):
    """(b(B*fraction)-b(0))/(b(B)-b(0)) for the frozen renewal flow."""
    fraction = np.asarray(fraction, dtype=np.float64)
    if not np.isfinite(fraction).all() or (fraction < 0).any() or (fraction > 1).any():
        raise ValueError("finite service fractions in [0,1] required")
    return np.expm1(-profile.alpha*fraction)/math.expm1(-profile.alpha)


def output_derivatives(fraction, profile):
    x = normalized_output(fraction, profile)
    exponential = np.exp(-profile.alpha*np.asarray(fraction, dtype=np.float64))
    first = profile.alpha*exponential/(-math.expm1(-profile.alpha))
    return x, first, -profile.alpha*first


def root_cost(costs, probabilities, eta):
    costs, probabilities = np.asarray(costs, dtype=np.float64), np.asarray(probabilities, dtype=np.float64)
    if (costs.ndim != 1 or costs.shape != probabilities.shape or not len(costs)
            or not np.isfinite(costs).all() or not np.isfinite(probabilities).all()
            or (costs < 0).any() or (probabilities < 0).any()
            or abs(float(probabilities.sum())-1) > 2e-14):
        raise ValueError("finite nonnegative costs and normalized probabilities required")
    if isinstance(eta, bool) or not isinstance(eta, (int, float)) or not 0 <= eta <= 32:
        raise ValueError("eta must be in [0,32]")
    if eta == 0:
        return float(probabilities@costs)
    if eta < np.finfo(float).tiny:
        raise ArithmeticError("positive subnormal eta is outside the F64 evaluation profile")
    positive = probabilities > 0
    costs, probabilities = costs[positive], probabilities[positive]
    scaled = eta*costs
    if not np.isfinite(scaled).all():
        raise ArithmeticError("risk-scaled cost is not representable")
    if np.any((costs > 0) & (scaled == 0)):
        raise ArithmeticError("positive risk-scaled cost underflowed")
    if float(scaled.max()) < .5:
        return math.log1p(float(probabilities@np.expm1(scaled)))/eta
    shift = float(scaled.max())
    return (shift+math.log(float(probabilities@np.exp(scaled-shift))))/eta


def early_shares(value):
    x = np.asarray(value, dtype=np.float64)
    if (x.shape != (4,) or not np.isfinite(x).all() or (x < 0).any()
            or float(x.sum()) > 1):
        raise ValueError("four nonnegative early fractions with sum at most one required")
    return x


def event_costs(early, profile):
    """Eight terminal events: four deadline targets, then four revealed targets.

    No target is observed by the early policy. For each continued event, all
    carried service is assigned to its revealed target. This recourse is proved
    optimal for the frozen quality-only profile in THEORY_ZH.md.
    """
    x = early_shares(early)
    initial = normalized_output(x, profile)
    early_predictions = np.broadcast_to(initial, (4, 4))
    targets = np.eye(4)
    deadline = ((early_predictions-targets)**2).sum(-1)
    continued_fractions = np.broadcast_to(x, (4, 4)).copy()
    for target in range(4):
        continued_fractions[target, target] = 1-float(x[np.arange(4) != target].sum())
    continued_predictions = normalized_output(continued_fractions, profile)
    continued = ((continued_predictions-targets)**2).sum(-1)
    probabilities = np.r_[np.full(4, profile.hazard/4), np.full(4, (1-profile.hazard)/4)]
    return np.r_[deadline, continued], probabilities


def value(early, profile):
    costs, probabilities = event_costs(early, profile)
    return root_cost(costs, probabilities, profile.eta)


def scalar_terms(u, profile):
    if not isinstance(u, (int, float, np.floating)) or not math.isfinite(u) or not 0 <= u <= .25:
        raise ValueError("u must lie in [0,1/4]")
    g, gp, gpp = (float(x) for x in output_derivatives(u, profile))
    v, vp, vpp = (float(x) for x in output_derivatives(1-3*u, profile))
    deadline = (g-1)**2+3*g*g
    continued = (v-1)**2+3*g*g
    dp = 2*gp*(4*g-1)
    cp = -6*(v-1)*vp+6*g*gp
    dpp = 8*gp*gp+2*(4*g-1)*gpp
    cpp = 18*(vp*vp+(v-1)*vpp)+6*(gp*gp+g*gpp)
    h, eta = profile.hazard, profile.eta
    if h == 0:
        weight, other = 0.0, 1.0
    elif h == 1:
        weight, other = 1.0, 0.0
    else:
        logit = math.log(h)-math.log1p(-h)+eta*(deadline-continued)
        if logit >= 0:
            exponential = math.exp(-logit)
            weight, other = 1/(1+exponential), exponential/(1+exponential)
        else:
            exponential = math.exp(logit)
            weight, other = exponential/(1+exponential), 1/(1+exponential)
    first = weight*dp+other*cp
    second = weight*dpp+other*cpp+eta*weight*other*(dp-cp)**2
    return dict(deadline=deadline, continued=continued, deadline_derivative=dp,
                continued_derivative=cp, deadline_second=dpp, continued_second=cpp,
                deadline_weight=weight, continued_weight=other, first=first, second=second)


def solve(profile):
    """Unique real optimum has equal early shares; solve its scalar FOC in F64."""
    upper = -math.log1p(math.expm1(-profile.alpha)/4)/profile.alpha
    if profile.hazard == 0:
        u = 0.0
    elif profile.hazard == 1:
        u = upper
    else:
        u = brentq(lambda x: scalar_terms(x, profile)["first"], 0, upper,
                   xtol=1e-15, rtol=8*np.finfo(float).eps)
    terms = scalar_terms(u, profile)
    weight, gap = terms["deadline_weight"], terms["deadline"]-terms["continued"]
    derivative_gap = terms["deadline_derivative"]-terms["continued_derivative"]
    product = weight*terms["continued_weight"]
    du_eta = -product*gap*derivative_gap/terms["second"]
    du_hazard = None
    if 0 < profile.hazard < 1:
        du_hazard = (-product*derivative_gap
                     /(profile.hazard*(1-profile.hazard)*terms["second"]))
    allocation = [u]*4+[1-4*u]
    optimum = value(allocation[:4], profile)
    wait = value([0.]*4, profile)
    return dict(budget=profile.budget, hazard=profile.hazard, eta=profile.eta,
                early_allocation=allocation, optimum=optimum,
                wait_all_cost=wait, best_blind_cost=.75,
                gain_over_wait=wait-optimum, gain_over_blind=.75-optimum,
                blind_early_per_modality=upper, first_order_residual=terms["first"],
                scalar_curvature=terms["second"], du_deta=du_eta, du_dhazard=du_hazard,
                **terms)
