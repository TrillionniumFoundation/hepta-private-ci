"""Fixed four-contrast extension of the qualified exact_confirmation helpers.

No source/freshness authority. No NumPy, model, sampler or arm selection.
"""
from collections import Counter
from fractions import Fraction
import hashlib
import math
import struct
from reference import exact_confirmation as E

N = 4096
CONTRASTS = ("EDIT-KEEP", "EDIT-GD128_EIGHTH")
FAMILY = tuple((domain, contrast) for domain in ("IID", "OOD") for contrast in CONTRASTS)
BOUNDS = {"IID": Fraction(1263, 500), "OOD": Fraction(3051, 1000)}
MAX_BITS = 4_600_000
CI_STEPS = 24


def rational(q):
    return dict(numerator=str(q.numerator), denominator=str(q.denominator))


def integer_pin(n):
    if type(n) is not int or n < 0 or n.bit_length() > MAX_BITS:
        raise ValueError("bounded nonnegative exact integer")
    raw = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "little")
    return dict(bits=n.bit_length(), bytes=len(raw), le_sha256=hashlib.sha256(raw).hexdigest())


def power(n, k, work, budget):
    E.tick(work, budget, "integer_power_calls_attempted")
    if n < 0 or not 0 <= k <= N or n.bit_length() * k > MAX_BITS:
        raise OverflowError("pre-operation statistical integer bound")
    value = pow(n, k)
    work["integer_power_calls_completed"] = work.get("integer_power_calls_completed", 0) + 1
    return value


def product(values, work, budget):
    values = list(values)
    while len(values) > 1:
        next_level = []
        for i in range(0, len(values) - 1, 2):
            a, b = values[i:i + 2]
            E.tick(work, budget, "balanced_integer_products_attempted")
            if a.bit_length() + b.bit_length() > MAX_BITS:
                raise OverflowError("pre-operation statistical product bound")
            next_level.append(a * b)
            work["balanced_integer_products_completed"] = work.get("balanced_integer_products_completed", 0) + 1
        if len(values) % 2:
            next_level.append(values[-1])
        values = next_level
    return values[0] if values else 1


def mixture(counts, bound, mu, work, budget):
    """One common denominator; fixed weights4,2,1,1 over8. Never round."""
    E.tick(work, budget, "mixture_evaluations_attempted")
    count = sum(counts.values())
    if not 1 <= count <= N or not -bound < mu <= bound:
        raise ValueError("bounded fixed mixture domain")
    scale = math.lcm(bound.denominator, mu.denominator, *(v.denominator for v in counts))
    b, m = int(bound * scale), int(mu * scale)
    denominator_factor = 8 * (b + m)
    components = []
    for rho_denominator in (1, 2, 4, 8):
        terms = []
        for value, multiplicity in counts.items():
            if not -bound <= value <= bound or type(multiplicity) is not int or multiplicity < 1:
                raise ValueError("source-bounded retained observations")
            factor = denominator_factor + (8 // rho_denominator) * (int(value * scale) - m)
            terms.append(power(factor, multiplicity, work, budget))
        components.append(product(terms, work, budget))
    numerator = sum(w * v for w, v in zip((4, 2, 1, 1), components))
    denominator = 8 * power(denominator_factor, count, work, budget)
    if max(numerator.bit_length(), denominator.bit_length() + 8) > MAX_BITS:
        raise OverflowError("bounded mixture comparison")
    passed = numerator > 160 * denominator
    work["mixture_evaluations_completed"] = work.get("mixture_evaluations_completed", 0) + 1
    return passed, dict(numerator=integer_pin(numerator), denominator=integer_pin(denominator),
                       component_numerators=[integer_pin(v) for v in components])


def binomial_reject(n, k, probability, work, budget):
    """Exact CDF_p(k)<1/160. n may be small only in manufactured controls."""
    E.tick(work, budget, "binomial_evaluations_attempted")
    if (not 1 <= n <= N or not 0 <= k <= n or not 0 <= probability <= 1
            or probability.denominator > 1 << CI_STEPS):
        raise ValueError("binomial support")
    if k == n or probability == 0:
        passed = False
    elif probability == 1:
        passed = True
    else:
        a, q = probability.numerator, probability.denominator
        term = power(q - a, n, work, budget)
        total = term
        for j in range(k):
            E.tick(work, budget, "binomial_recurrence_steps_attempted")
            term, remainder = divmod(term * (n - j) * a, (j + 1) * (q - a))
            if remainder:
                raise ArithmeticError("exact binomial integer recurrence")
            total += term
            work["binomial_recurrence_steps_completed"] = work.get("binomial_recurrence_steps_completed", 0) + 1
        passed = 160 * total < power(q, n, work, budget)
    work["binomial_evaluations_completed"] = work.get("binomial_evaluations_completed", 0) + 1
    return passed


def intervals(counts, bound, tails, work, budget):
    lo, hi = -bound, bound
    if all(value == -bound for value in counts):
        hi = lo
    else:
        for _ in range(CI_STEPS):
            mid = (lo + hi) / 2
            if mixture(counts, bound, mid, work, budget)[0]:
                lo = mid
            else:
                hi = mid
    mean = dict(lower=rational(lo), upper=rational(hi),
                conservative_lower_display=float(lo), inversion_steps=CI_STEPS,
                endpoint_rule="At mean=-B the null is the point mass -B; any larger observation rejects it.")
    lo, hi = Fraction(0), Fraction(1)
    if tails == N:
        lo = hi
    else:
        for _ in range(CI_STEPS):
            mid = (lo + hi) / 2
            if binomial_reject(N, tails, mid, work, budget):
                hi = mid
            else:
                lo = mid
    return mean, dict(lower=rational(lo), upper=rational(hi),
                      conservative_upper_display=float(hi), inversion_steps=CI_STEPS)


def summarize(values, domain, work, budget):
    if type(values) not in (list, tuple) or len(values) != N:
        raise ValueError("all4096 original difference words required")
    bound, counts, raw, total, tails = BOUNDS[domain], Counter(), bytearray(), Fraction(0), 0
    E.tick(work, budget, "contrasts_attempted")
    for value in values:
        E.tick(work, budget, "paired_words_checked")
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("original finite binary64 word")
        represented = Fraction.from_float(value)
        if not -bound <= represented <= bound:
            raise ValueError("predeclared source bound; never clip")
        counts[represented] += 1
        raw.extend(struct.pack("<d", value))
        total = E.add(total, represented, work, budget)
        tails += represented < E.BAD_TAIL
    passed, certificate = mixture(counts, bound, E.DELTA, work, budget)
    tail_passed = binomial_reject(N, tails, Fraction(1, 100), work, budget)
    mean_ci, tail_ci = intervals(counts, bound, tails, work, budget)
    E.tick(work, budget, "contrasts_completed")
    return dict(n=N, paired_difference_f64_le_sha256=hashlib.sha256(raw).hexdigest(),
        uniform_bound=rational(bound), sample_mean_exact=E.exact_value(total / N),
        sample_mean_display=float(total / N), worst_f64_le_hex=struct.pack("<d", min(values)).hex(),
        mixture=certificate, exact_mixture_mean_test_pass=passed,
        bad_tail_count=tails, exact_binomial_1pct_tail_test_pass=tail_passed,
        empirical_zero_regression_pass=tails == 0, mean_lower_bound_bracket=mean_ci,
        binomial_upper_bound_bracket=tail_ci, delta_of_F64_means_evaluated=False)


def evaluate_family(family, work, budget=lambda: None):
    """The supplied mapping keys are (domain,contrast); no partial-family result."""
    E.tick(work, budget, "families_attempted")
    if type(family) is not dict or set(family) != set(FAMILY):
        raise ValueError("exactly two domains by two predeclared contrasts")
    results = {domain + "/" + contrast: summarize(family[(domain, contrast)], domain, work, budget)
               for domain, contrast in FAMILY}
    statistical = all(r["exact_mixture_mean_test_pass"] and r["exact_binomial_1pct_tail_test_pass"] for r in results.values())
    empirical = all(r["empirical_zero_regression_pass"] for r in results.values())
    result = dict(schema="hepta-fit53-four-arm-exact-statistics-v1",
        status="COMPLETE_CONDITIONAL_STATISTICAL_ARITHMETIC", results=results,
        all_eight_statistical_gates_pass=statistical, all_four_empirical_regression_gates_pass=empirical,
        statistical_evidence_but_regression_gate_failed=statistical and not empirical,
        all_primary_arithmetic_gates_pass=statistical and empirical,
        mean_null_threshold=E.exact_value(E.DELTA), rhos=["1", "1/2", "1/4", "1/8"],
        weights=["1/2", "1/4", "1/8", "1/8"], primary_tests=8,
        per_test_alpha=rational(E.ALPHA), family_false_rejection_bound=rational(Fraction(1, 20)),
        source_and_freshness_authenticated=False, operational_completion_authenticated=False,
        sampling_independence_authenticated=False, original_empirical_mean_gate_evaluated=False,
        production_adoption=False, entropy_draws=0, model_calls=0,
        cost_scope="Exact operation-call counts; full CPU/IO belongs to the separate bounded owner.")
    E.tick(work, budget, "complete_certificate_encodings_attempted")
    final_work = dict(work, families_completed=work.get("families_completed", 0) + 1)
    result["work"] = final_work
    if len(E.canonical(result)) > E.MAX_CERTIFICATE_BYTES:
        raise ValueError("complete statistical certificate exceeds64KiB")
    budget(); work.clear(); work.update(final_work)
    return result
