"""Source-only exact reference for finite-law common-box NDU monotonicity.

No square roots, floating-point inputs, numerical optimizer, model or sample.
The output concerns the mathematical law/convex hull explicitly supplied.
It does not authenticate a real task's law, payoff, costs or conic encoding.
Import only defines functions/constants; no case or target computation runs.
"""
from fractions import Fraction

MAX_DIMENSION = 64
MAX_VERTICES = 32
MAX_INPUT_BITS = 256
MAX_WORK_BITS = 32768
SCHEMA = "hepta.ndu-common-box.exact-reference-result.v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(q):
    require(type(q) is Fraction and
            max(abs(q.numerator).bit_length(), q.denominator.bit_length())
            <= MAX_WORK_BITS, "Exact intermediate bit cap")
    return q


def rational(value):
    require(type(value) in (list, tuple) and len(value) == 2,
            "Rational must be an integer numerator/denominator pair")
    n, d = value
    require(type(n) is int and type(d) is int and d > 0,
            "Exact integers only; no bool/float and positive denominator")
    require(max(abs(n).bit_length(), d.bit_length()) <= MAX_INPUT_BITS,
            "Input rational bit cap")
    return Fraction(n, d)


def encode(q):
    require(type(q) is Fraction, "Exact rational output")
    return [str(q.numerator), str(q.denominator)]


def law(raw):
    require(type(raw) in (list, tuple) and 1 <= len(raw) <= MAX_DIMENSION,
            "Bounded nonempty finite law")
    values = tuple(rational(v) for v in raw)
    require(all(0 <= v <= 1 for v in values), "Probabilities in [0,1]")
    total = Fraction(0)
    for v in values:
        total = bounded(total + v)
    require(total == 1, "Probabilities sum exactly to one")
    return values


def parameters(spec):
    a, b, beta, delta = (rational(spec[k]) for k in ("a", "b", "beta", "delta"))
    require(a <= b and beta >= 0 and delta > 0,
            "Finite common box, beta >= 0 and delta > 0")
    return a, b, bounded(b - a), beta, delta


def criterion(probability, width, beta, delta):
    """Sign is equivalent to beta*L(probability) <= 1 at positive support.

    At probability=0 this is ONLY a positive-support limiting test, never a
    restriction on an identically zero-probability coordinate.
    """
    require(type(probability) is Fraction and 0 <= probability <= 1,
            "Exact probability for algebraic criterion")
    width2 = bounded(width * width)
    complement = bounded(1 - probability)
    variance_term = bounded(bounded(width2 * probability * complement) / delta)
    risk_term = bounded(beta * beta * width2 * complement * complement)
    return bounded(1 + variance_term - risk_term)


def coordinate_range(index, lower, upper, width, beta, delta):
    require(type(index) is int and 0 <= index < MAX_DIMENSION and
            type(lower) is Fraction and type(upper) is Fraction and
            0 <= lower <= upper <= 1, "Exact probability coordinate interval")
    item = dict(index=index, minimum_probability=encode(lower),
                maximum_probability=encode(upper))
    if upper == 0:
        item.update(branch="IDENTICALLY_ZERO_PROBABILITY",
                    positive_support_infimum=None,
                    limiting_rational_criterion=None,
                    condition_holds=True,
                    payoff_coordinate_affects_every_supported_law=False)
        return item
    # The image is a convex interval. If lower=0<upper, positive probabilities
    # approach zero even though the endpoint law itself ignores this coordinate.
    s = criterion(lower, width, beta, delta)
    if width == 0:
        branch = "DEGENERATE_COMMON_BOX"
    elif lower == 1:
        branch = "DETERMINISTIC_COORDINATE"
    elif lower == 0:
        branch = "ARBITRARILY_SMALL_POSITIVE_PROBABILITY"
    else:
        branch = "POSITIVE_PROBABILITY_MINIMUM"
    item.update(branch=branch,
                positive_support_infimum=encode(lower),
                limiting_rational_criterion=encode(s),
                condition_holds=s >= 0,
                payoff_coordinate_affects_every_supported_law=lower > 0)
    return item


def exact_result(mode, vertices, a, b, width, beta, delta, additional=None):
    require(type(vertices) is tuple and 1 <= len(vertices) <= MAX_VERTICES,
            "Bounded exact convex-hull vertex count")
    n = len(vertices[0])
    require(1 <= n <= MAX_DIMENSION and
            all(type(v) is tuple and len(v) == n for v in vertices),
            "Equal finite law dimension")
    # Every supplied/constructed vertex has already been normalized exactly.
    rows = []
    for i in range(n):
        lower = min(v[i] for v in vertices)
        upper = max(v[i] for v in vertices)
        rows.append(coordinate_range(i, lower, upper, width, beta, delta))
    holds = all(v["condition_holds"] for v in rows)
    out = dict(schema=SCHEMA, input_mode=mode,
        parameters=dict(a=encode(a), b=encode(b), width=encode(width),
                        beta=encode(beta), delta=encode(delta)),
        dimension=n, explicitly_defined_law_vertices=len(vertices),
        exact_probability_vertices=[[encode(q) for q in v] for v in vertices],
        coordinate_conditions=rows,
        all_laws_in_defined_set_common_box_order_nondecreasing=holds,
        universal_box_hypograph_value_equivalence=holds,
        actual_task_covered=False,
        actual_conic_program_admitted=False,
        robust_NDU_minimum_at_vertices_claimed=False,
        float_inputs_or_sqrt_used=False,
        parameter_or_policy_optimization_performed=False,
        law_scope="Exactly the supplied fixed law or the complete convex hull of the specified vertices.",
        required_external_semantics=[
            "Trusted fixed law or complete probability-set definition",
            "Complete same-unit payoff including all costs on one causal scenario space",
            "A valid common payoff box for every feasible decision",
            "Auxiliary-only hypograph variables, or an independently proved substitution property",
            "For a convex conic optimization claim: actual concavity, feasible-set and finite cone representations"
        ])
    if additional is not None:
        out["interval_input"] = additional
    return out


def analyze(spec):
    """Analyze one exact finite mathematical input; no execution authorization.

    Accepted modes:
      fixed: law
      hull: vertices, defining their complete convex hull
      interval: law0, law1, t_lower, t_upper in [0,1]

    All scalar inputs are [integer numerator, positive integer denominator].
    Caller-supplied semantic/trust flags are rejected as unknown input keys.
    """
    require(type(spec) is dict, "Exact specification object")
    mode = spec.get("mode")
    base = {"mode", "a", "b", "beta", "delta"}
    extras = {"fixed": {"law"},
              "hull": {"vertices"},
              "interval": {"law0", "law1", "t_lower", "t_upper"}}
    require(type(mode) is str and mode in extras and set(spec) == base | extras[mode],
            "Known exact mode and no extra authority fields")
    a, b, width, beta, delta = parameters(spec)
    if mode == "fixed":
        v = law(spec["law"])
        return exact_result(mode, (v,), a, b, width, beta, delta)
    if mode == "hull":
        raw = spec["vertices"]
        require(type(raw) in (list, tuple) and 1 <= len(raw) <= MAX_VERTICES,
                "Finite complete convex-hull representation")
        vertices = tuple(law(x) for x in raw)
        return exact_result(mode, vertices, a, b, width, beta, delta)
    p0, p1 = law(spec["law0"]), law(spec["law1"])
    require(len(p0) == len(p1), "Same affine-law dimension")
    lo, hi = rational(spec["t_lower"]), rational(spec["t_upper"])
    require(0 <= lo <= hi <= 1, "Closed mixing interval inside [0,1]")
    vertices = []
    for t in (lo, hi):
        v = tuple(bounded(bounded((1-t)*x) + bounded(t*y))
                  for x, y in zip(p0, p1))
        require(all(0 <= q <= 1 for q in v), "Constructed finite law bounds")
        total = Fraction(0)
        for q in v:
            total = bounded(total + q)
        require(total == 1, "Constructed law remains exactly normalized")
        vertices.append(v)
    return exact_result(mode, tuple(vertices), a, b, width, beta, delta,
        dict(t_lower=encode(lo), t_upper=encode(hi),
             law0=[encode(q) for q in p0], law1=[encode(q) for q in p1]))


def verify_hand_case(case):
    """Optional future fixture interface; not called by import.

    Expected outputs are hand-written literals in FIXED_CASES.json. An expected
    rejection is a domain/type rejection, not proof that an objective is
    nonmonotone. No expected value is generated by this reference.
    """
    require(type(case) is dict and
            set(case) == {"id", "input", "expected", "hand_check"},
            "Hand case has exactly four fields")
    require(type(case["id"]) is str and type(case["hand_check"]) is str,
            "Case identity and independent handwritten explanation")
    expected = case["expected"]
    require(type(expected) is dict and expected.get("kind") in
            ("RETURN", "VALUE_ERROR"), "Known expected case outcome")
    try:
        actual = analyze(case["input"])
    except ValueError:
        require(expected["kind"] == "VALUE_ERROR", "Unexpected input rejection")
        return dict(id=case["id"],matched=True,outcome="VALUE_ERROR",
                    reference_calls=1)
    require(expected["kind"] == "RETURN", "Expected rejection did not occur")
    require(set(expected) == {"kind", "monotone", "criteria", "branches"},
            "Exact expected result fields")
    require(type(expected["monotone"]) is bool and
            actual["all_laws_in_defined_set_common_box_order_nondecreasing"]
            is expected["monotone"], "Expected monotonicity predicate")
    observed_criteria = [x["limiting_rational_criterion"]
                        for x in actual["coordinate_conditions"]]
    observed_branches = [x["branch"] for x in actual["coordinate_conditions"]]
    require(observed_criteria == expected["criteria"] and
            observed_branches == expected["branches"],
            "Independent hand-written signs, exact fractions and support cases")
    require(actual["actual_task_covered"] is False and
            actual["robust_NDU_minimum_at_vertices_claimed"] is False,
            "Mathematical output is not semantic authority")
    return dict(id=case["id"],matched=True,outcome="RETURN",
                reference_calls=1,mathematical_result=actual)

