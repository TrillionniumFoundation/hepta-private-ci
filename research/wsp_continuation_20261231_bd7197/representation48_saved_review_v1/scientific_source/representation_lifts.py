"""Unexecuted adapter proposal for the original 48-coordinate research readout.
No model/filter/RNG/native/field fitting. Provenance must be authenticated by
the independent owner, not by this library or caller-supplied flags.
"""
from fractions import Fraction
import math
import struct

SCHEMA = "hepta.representation48.saved-gaussian-lifts.v1"
ARM_ORDER = ("ORIGINAL_JOINT", "ORIGINAL_INDEPENDENT",
             "GAUSSIAN_MARGINAL_ONLY", "GAUSSIAN_INDEPENDENT",
             "GAUSSIAN_JOINT_PUSHFORWARD")
# Binary64 values from original CLOCK, not the F32 regime NPZ.
GRID_P = (0.6, 0.75, 0.9)
GRID_H = (0.0, 0.02, 0.1, 0.3)
NODES, STATE_WORDS, TERMINAL_CURSOR = 33, 2178, 64


def require(value, message):
    if not value:
        raise ValueError(message)


def f64_fraction(value, *, positive=False):
    require(type(value) is float and math.isfinite(value),
            "finite original binary64 value required")
    require(not positive or value > 0.0, "positive mass required")
    return Fraction.from_float(value)


def joint24(values):
    require(type(values) is tuple and len(values) == 24,
            "original interleaved plus/minus 12-by-2 tuple")
    q = tuple(f64_fraction(v, positive=True) for v in values)
    total = sum(q, Fraction(0))
    require(abs(total-1) <= Fraction(1, 10**12), "joint total tolerance")
    return q, total


def _nearest(value, centres):
    return min(range(len(centres)), key=lambda i: (abs(value-centres[i]), i))


def node_bin_map(p_nodes, h_nodes):
    require(type(p_nodes) is tuple and type(h_nodes) is tuple
            and len(p_nodes) == len(h_nodes) == NODES,
            "all original qualified node literals")
    ps = tuple(f64_fraction(x) for x in p_nodes)
    hs = tuple(f64_fraction(x) for x in h_nodes)
    require(all(Fraction(1, 2) < x < 1 for x in ps)
            and all(0 < x < Fraction(1, 2) for x in hs), "node domain")
    require(all(a < b for a, b in zip(ps, ps[1:]))
            and all(a < b for a, b in zip(hs, hs[1:])), "strict node order")
    gp = tuple(Fraction.from_float(x) for x in GRID_P)
    gh = tuple(Fraction.from_float(x) for x in GRID_H)
    mapping = tuple(4*_nearest(p, gp)+_nearest(h, gh)
                    for p in ps for h in hs)
    require(set(mapping) == set(range(12)), "each bin contains a node")
    return mapping


def pushforward_saved_gaussian(masses, mapping, *, cursor):
    """Full sign x p-node x h-node state, never a summary reshape.

    Source: negative block then positive block, p-major/h-minor.
    Destination: 12 old-grid bins, plus then minus within each bin.
    This is a coarsened Gaussian-node joint, NOT an old 12-HMM posterior.
    Its bins do not inherit the old transition kernel.
    """
    require(type(cursor) is int and cursor == TERMINAL_CURSOR, "T=64 terminal")
    require(type(masses) is tuple and len(masses) == STATE_WORDS,
            "all 2178 original F64 words")
    require(type(mapping) is tuple and len(mapping) == NODES*NODES
            and all(type(i) is int and 0 <= i < 12 for i in mapping),
            "complete fixed mapping")
    q = [Fraction(0) for _ in range(24)]
    for sign in (0, 1):
        for k, hypothesis in enumerate(mapping):
            mass = f64_fraction(masses[sign*NODES*NODES+k], positive=True)
            q[2*hypothesis+(1 if sign == 0 else 0)] += mass
    q = tuple(q)
    total = sum(q, Fraction(0))
    require(all(x > 0 for x in q)
            and abs(total-1) <= Fraction(1, 10**12), "state normalization")
    return q, total

def _independent(hypothesis_masses, plus_probability):
    require(type(hypothesis_masses) is tuple and len(hypothesis_masses) == 12
            and all(type(x) is Fraction and x > 0 for x in hypothesis_masses),
            "exact positive hypothesis masses")
    require(type(plus_probability) is Fraction and 0 < plus_probability < 1,
            "interior sign marginal")
    return tuple(x for w in hypothesis_masses
                 for x in (w*plus_probability, w*(1-plus_probability)))


def _round_design(target):
    rounded = tuple(float(x) for x in target)
    require(all(math.isfinite(x) and x > 0 for x in rounded),
            "no clipping or underflow substitution")
    errors = tuple(Fraction.from_float(y)-x for x, y in zip(target, rounded))
    return dict(exact_target=target, consumer_q=rounded,
                exact_rounding_error=errors,
                rounding_l1=sum(map(abs, errors), Fraction(0)))


def fixed_five_designs(original_q, gaussian_q, gaussian_total):
    """Keep original total exactly before disclosed F64 rounding.
    ORIGINAL_JOINT preserves original F64 words. The four other exact targets
    have the same raw total t, which may be very slightly different from 1.
    """
    old, total = joint24(original_q)
    require(type(gaussian_q) is tuple and len(gaussian_q) == 24
            and all(type(x) is Fraction and x > 0 for x in gaussian_q)
            and type(gaussian_total) is Fraction
            and sum(gaussian_q, Fraction(0)) == gaussian_total
            and abs(gaussian_total-1) <= Fraction(1, 10**12),
            "complete projected Gaussian state")
    wo = tuple(old[2*j]+old[2*j+1] for j in range(12))
    wg = tuple((gaussian_q[2*j]+gaussian_q[2*j+1])*total/gaussian_total
               for j in range(12))
    po = sum(old[::2], Fraction(0))/total
    pg = sum(gaussian_q[::2], Fraction(0))/gaussian_total
    targets = {
        "ORIGINAL_INDEPENDENT": _independent(wo, po),
        "GAUSSIAN_MARGINAL_ONLY": _independent(wo, pg),
        "GAUSSIAN_INDEPENDENT": _independent(wg, pg),
        "GAUSSIAN_JOINT_PUSHFORWARD":
            tuple(x*total/gaussian_total for x in gaussian_q),
    }
    require(all(sum(q, Fraction(0)) == total for q in targets.values()),
            "exact target total changed")
    output = {"ORIGINAL_JOINT": dict(
        exact_target=old, consumer_q=original_q,
        exact_rounding_error=(Fraction(0),)*24, rounding_l1=Fraction(0))}
    for name in ARM_ORDER[1:]:
        output[name] = _round_design(targets[name])
    return output, dict(original_total=total, gaussian_total=gaussian_total,
                        original_plus_probability=po,
                        gaussian_plus_probability=pg,
                        original_hypothesis_masses=wo,
                        scaled_gaussian_hypothesis_masses=wg,
                        inferred_old12_dynamics=False,
                        authenticated_provenance=False)


def exact_field_rows(raw):
    require(type(raw) is bytes and len(raw) == 384, "all 96 original F32 words")
    words = struct.unpack("<96f", raw)
    require(all(math.isfinite(x) for x in words), "finite field")
    rows = tuple(tuple(Fraction.from_float(words[48*i+j]) for j in range(48))
                 for i in range(2))
    require(all(a == -b for a, b in zip(rows[0], rows[1])),
            "original centered rows")
    return rows


def exact_linear_score(raw_field, old24, posterior24):
    rows = exact_field_rows(raw_field)
    require(type(old24) is tuple and len(old24) == 24, "fixed old24 feature")
    h = tuple(f64_fraction(v) for v in old24)
    require(all(abs(v) <= Fraction(1)+Fraction(2, 10**12) for v in h),
            "original bounded features")
    require(type(posterior24) is tuple and len(posterior24) == 24
            and all(type(v) is Fraction for v in posterior24), "exact q")
    design = h+posterior24
    values = tuple(sum((a*x for a, x in zip(w, design)), Fraction(0))
                   for w in rows)
    return values[1]-values[0]

def ideal_posterior_simplex_interval(raw_field, old24, total):
    """Fixed-head IDEAL fixed-total domain, not the whole weight domain.
    Actual F64 all-domain exclusion additionally needs a qualified UNIFORM
    readout error bound. Observed per-row errors do not supply that.
    """
    require(type(total) is Fraction and total > 0, "exact positive total")
    rows = exact_field_rows(raw_field)
    require(type(old24) is tuple and len(old24) == 24, "old24 feature row")
    h = tuple(f64_fraction(x) for x in old24)
    require(all(abs(v) <= Fraction(1)+Fraction(2, 10**12) for v in h),
            "original bounded features")
    coefficients = tuple(b-a for a, b in zip(rows[0], rows[1]))
    fixed = sum((c*x for c, x in zip(coefficients[:24], h)), Fraction(0))
    low = fixed+total*min(coefficients[24:])
    high = fixed+total*max(coefficients[24:])
    verdict = ("ALWAYS_PLUS_IDEAL" if low > 0 else
               "ALWAYS_MINUS_IDEAL" if high <= 0 else "NOT_RULED_OUT")
    return dict(fixed_old_score=fixed, minimum=low, maximum=high,
                domain="FIXED_HEAD_IDEAL_POSTERIOR_SIMPLEX",
                classification=verdict, whole_weight_domain=False,
                actual_float_uniform_error_bound_present=False)


def observed_readout_error(actual_score, raw_field, old24, exact_target):
    """One actually evaluated readout, not a uniform backend error bound."""
    ideal = exact_linear_score(raw_field, old24, exact_target)
    actual = f64_fraction(actual_score)
    return dict(ideal_score=ideal, actual_score=actual,
                absolute_error=abs(actual-ideal),
                scope="ONE_ACTUALLY_EVALUATED_ROW_ONLY")


def terminal_value_from_action(action, terminal_latent):
    """Existing synthetic terminal correct-class utility; not trading."""
    require(type(action) is int and action in (-1, 1), "binary action")
    require(type(terminal_latent) is int and terminal_latent in (-1, 1),
            "sealed terminal evaluation label")
    return int(action == terminal_latent)


def primary_association_decomposition(raw_field, exact_target):
    """Exact normalization-aware identity for an admitted primary head.

    q may sum to t != 1.  Normalize r=q/t, w_h=r(h,+)+r(h,-),
    m=E_r[Z].  The original posterior score is exactly
    t * (m*sum(a_h*w_h) + sum(a_h*(r(h,+)-r(h,-)-w_h*m))).
    This does not establish that the head is Bayes optimal or that joint
    information is necessary for predicting the current binary Z.
    """
    rows = exact_field_rows(raw_field)
    require(type(exact_target) is tuple and len(exact_target) == 24
            and all(type(x) is Fraction and x >= 0 for x in exact_target),
            "exact nonnegative 24-coordinate target")
    total = sum(exact_target, Fraction(0))
    require(total > 0, "positive target total")
    c = tuple(rows[1][j]-rows[0][j] for j in range(24, 48))
    a = c[::2]
    require(all(v >= 0 for v in a) and c[1::2] == tuple(-v for v in a),
            "original nonnegative paired primary coefficients")
    r = tuple(x/total for x in exact_target)
    w = tuple(r[2*j]+r[2*j+1] for j in range(12))
    d = tuple(r[2*j]-r[2*j+1] for j in range(12))
    m = sum(d, Fraction(0))
    residual = tuple(dj-wj*m for dj, wj in zip(d, w))
    require(sum(residual, Fraction(0)) == 0, "normalized association sum")
    marginal = total*m*sum((aj*wj for aj, wj in zip(a, w)), Fraction(0))
    association = total*sum((aj*rj for aj, rj in zip(a, residual)), Fraction(0))
    posterior_score = sum((cj*qj for cj, qj in zip(c, exact_target)), Fraction(0))
    require(marginal+association == posterior_score, "exact decomposition")
    constant_a = len(set(a)) == 1
    require(not constant_a or association == 0, "constant-a association cancels")
    return dict(total=total, sign_mean=m, marginal_term=marginal,
                association_term=association, posterior_score=posterior_score,
                all_a_equal=constant_a,
                current_Z_Bayes_requires_only_sign_marginal=True,
                future_value_sufficiency_not_established=True)

