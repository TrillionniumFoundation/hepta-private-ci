"""Unexecuted exact-rational reference for the depth-two quotient theorem.

No model, target, native, codec, exp/log, file or network operation occurs.
Results are conditional mathematical bounds, not authenticated deployment
admission. Source and AST review do not constitute numerical qualification.
Two atoms, at most four compared classes, and <=4096-bit input Fractions
bound the finite algebra. This is not a CPU or measured-time guarantee.
"""

from dataclasses import dataclass
from fractions import Fraction as Q


LOW, HIGH = Q(-7, 20), Q(1)
WIDTH, L, ETA, AMAX = Q(27, 20), Q(20, 21), Q(4), Q(1, 4)
INPUT_BITS = 4096


def fraction(x, name, *, nonnegative=False):
    if type(x) is not Q:
        raise TypeError(name + " requires an exact Fraction")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > INPUT_BITS:
        raise ValueError(name + " exceeds the input bit cap")
    if nonnegative and x < 0:
        raise ValueError(name + " must be nonnegative")
    return x


def fixed_tuple(x, n, name):
    if type(x) is not tuple or len(x) != n:
        raise TypeError(name + " requires a fixed-size tuple")
    return x


def errors(x, n, name):
    return tuple(fraction(v, name, nonnegative=True)
                 for v in fixed_tuple(x, n, name))


@dataclass(frozen=True)
class Law:
    weights: tuple
    increments: tuple
    classes: tuple


@dataclass(frozen=True)
class Driver:
    rho: Q
    cubic: Q
    amplitude: Q
    fee: Q


def population(law):
    """Do not collapse physical variance when both successors share a class."""
    if type(law) is not Law:
        raise TypeError("exact Law required")
    w = tuple(fraction(x, "weight")
              for x in fixed_tuple(law.weights, 2, "weights"))
    x = tuple(fraction(v, "increment")
              for v in fixed_tuple(law.increments, 2, "increments"))
    labels = fixed_tuple(law.classes, 2, "classes")
    if min(w) <= 0 or x[0] >= x[1]:
        raise ValueError("two positive atoms with ordered distinct increments")
    if any(type(z) is not str or not z or len(z) > 256 for z in labels):
        raise ValueError("bounded nonempty visible class labels required")
    total = w[0] + w[1]
    p = (w[0] / total, w[1] / total)
    mean = p[0] * x[0] + p[1] * x[1]
    covariance = sum((p[i] * (x[i] - mean) ** 2 for i in range(2)), Q())
    if covariance <= 0:
        raise ValueError("positive population covariance required")
    P, a = {}, {}
    for i, z in enumerate(labels):
        P[z] = P.get(z, Q()) + p[i]
        a[z] = a.get(z, Q()) + p[i] * (x[i] - mean)
    if sum(P.values(), Q()) != 1 or sum(a.values(), Q()) != 0:
        raise ArithmeticError("exact probability/centering identity failed")
    return dict(p=p, mean=mean, covariance=covariance, P=P, a=a,
                d=x[1] - x[0], raw_mass=total)


def driver(d):
    if type(d) is not Driver:
        raise TypeError("exact Driver required")
    r, k, a, c = (fraction(v, "driver") for v in
                  (d.rho, d.cubic, d.amplitude, d.fee))
    if not Q(1, 20) <= r <= Q(1, 8):
        raise ValueError("rho outside declared source envelope")
    if not 0 <= k <= Q(1, 16) or not 0 <= a <= AMAX or not 0 <= c <= 1:
        raise ValueError("cubic/amplitude/fee outside bounded helper domain")
    return d


def box_margin(law):
    s = population(law)
    return min(s["p"]) * s["d"] ** 2 - 2 * AMAX * WIDTH


def c0_defect(law, reference_law, coefficients, reference_coefficients):
    """Whole-box scalar bound; class meaning, provenance and invariance external."""
    s, r = population(law), population(reference_law)
    c, v = driver(coefficients), driver(reference_coefficients)
    margins = (box_margin(law), box_margin(reference_law))
    if min(margins) <= 0:
        raise ValueError("common monotonicity certificate not established")
    labels = tuple(sorted(set(law.classes + reference_law.classes)))
    tv = sum((abs(s["P"].get(z, Q()) - r["P"].get(z, Q()))
              for z in labels), Q()) / 2
    da = sum((abs(s["a"].get(z, Q()) - r["a"].get(z, Q()))
              for z in labels), Q())
    dc = abs(s["covariance"] - r["covariance"])
    cmin = min(s["covariance"], r["covariance"])
    anorm = sum((abs(x) for x in r["a"].values()), Q())
    dz = WIDTH * da / (2 * cmin) + WIDTH * anorm * dc / (2 * cmin ** 2)
    # Whole-box monotonicity and constant corners give uncharged y in
    # [-1/3,20/21], hence |y|<=1. This is not a bound on root entry fees.
    bound = abs(c.fee - v.fee) + L * (
        WIDTH * tv + abs(c.amplitude - v.amplitude) + AMAX * dz
        + abs(c.rho - v.rho) + abs(c.cubic - v.cubic)
    )
    return dict(conditional_upper=bound, tv=tv, centered_l1=da,
                covariance_difference=dc, covariance_lower=cmin,
                reference_centered_l1=anorm, z_upper=dz,
                whole_box_margins=margins, uncharged_y_bound=Q(1),
                requires_same_actions_and_units=True,
                requires_class_identity_and_child_invariance=True,
                certifies_original_ieee_graph=False)


def depth2_bound(terminal, continuation, aggregation, residual,
                 *, root_fee=Q(0), context_log=Q(0)):
    e, c = errors(terminal, 3, "terminal"), errors(continuation, 2, "continuation")
    a, r = errors(aggregation, 3, "aggregation"), errors(residual, 3, "residual")
    fee = fraction(root_fee, "root_fee", nonnegative=True)
    logs = fraction(context_log, "context_log", nonnegative=True)
    u = tuple(a[i] + r[i] for i in range(3))
    path = (u[0] + e[0],
            u[0] + c[0] + L * (u[1] + e[1]),
            u[0] + c[0] + L * (u[1] + c[1]) + L * L * (u[2] + e[2]))
    return dict(stop_depth_bounds=path, root_upper=max(path) + fee + logs / ETA,
                requires_uniform_defects_and_common_control_class=True)


def external_moment_bound(child_error, child_lower, child_upper,
                          transition_tv, fee_difference, exp_fee_upper):
    """exp_fee_upper must separately enclose exp(eta*c) for both costs."""
    e, lo, hi, tv, dc, ef = (
        fraction(v, "moment argument", nonnegative=True) for v in
        (child_error, child_lower, child_upper, transition_tv,
         fee_difference, exp_fee_upper)
    )
    if lo > hi or tv > 1 or ef <= 0:
        raise ValueError("invalid moment/probability/fee envelope")
    return dict(conditional_upper=ef * (e + (hi - lo) * tv + ETA * hi * dc),
                requires_independent_exp_certificate=True,
                requires_terminal_and_action_mixture_errors_separately=True)


def ce_error_bound(moment_error, common_positive_lower):
    e = fraction(moment_error, "moment_error", nonnegative=True)
    lower = fraction(common_positive_lower, "common_positive_lower")
    if lower <= 0:
        raise ValueError("both moments need a certified positive lower bound")
    return e / (ETA * lower)  # log(1+x)<=x, not a floating-point log.


def constrained_regret(ndu_error, ce_error, optimization_gap):
    ej, ec, gap = (fraction(v, "regret argument", nonnegative=True)
                   for v in (ndu_error, ce_error, optimization_gap))
    return dict(abstract_ce_margin=ec, true_comparator_ce_margin=2 * ec,
                common_robust_class_regret=2 * ej + gap,
                covers_unmargined_or_larger_policy_class=False)


def reserve_predicate(remaining, action_upper, stop_reserve):
    """Only additive operation counts; never a memory-peak or time theorem."""
    if type(remaining) is not tuple or not 1 <= len(remaining) <= 8:
        raise TypeError("one to eight resource coordinates required")
    fixed_tuple(action_upper, len(remaining), "action_upper")
    fixed_tuple(stop_reserve, len(remaining), "stop_reserve")
    for vector in (remaining, action_upper, stop_reserve):
        if any(type(v) is not int or not 0 <= v < 2 ** 63 for v in vector):
            raise ValueError("bounded nonnegative integer operations required")
    ok = all(action_upper[i] + stop_reserve[i] <= remaining[i]
             for i in range(len(remaining)))
    return dict(covered_by_supplied_bounds=ok,
                requires_all_positive_successors_to_complete=True,
                risk_budget_is_separate=True, automatic_adoption=False)
