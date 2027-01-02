"""Fixed fixtures only; target execution is delegated to the frozen audit runner."""
from dataclasses import replace
from decimal import Context, Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction as F
import time

SUITE_WORK, DECIMAL_PRECISION, ORACLE_BITS = 2_000_000, 120, 131072


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns() - start[0],
            "cpu_ns": time.process_time_ns() - start[1]}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def contained(bounds, value):
    require(bounds.lo <= value <= bounds.hi, "reference interval does not contain comparison value")


def decimal_q(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def decimal_point(bounds, value):
    q = F(value)
    bits = max(abs(q.numerator).bit_length(), q.denominator.bit_length())
    require(bits <= ORACLE_BITS, "Decimal comparison rational bit budget")
    contained(bounds, q)
    return {"decimal_120": str(value), "comparison_rational_bits": bits}


def decimal_context():
    return localcontext(Context(prec=DECIMAL_PRECISION, rounding=ROUND_HALF_EVEN,
                                Emin=-999999, Emax=999999))


def oracle_row(spec, x, label):
    with decimal_context():
        q = [decimal_q(a) * (-decimal_q(sum((z - t) ** 2 for z, t in zip(x, center))
                                         / (2 * spec.width))).exp()
             for a, center in zip(spec.masses, spec.centers)]
        totals = [sum(q[j] * decimal_q(spec.coefficients[j][v]) for j in range(len(q)))
                  for v in range(len(spec.coefficients[0]))]
        return {"gates": tuple(z / sum(q) for z in q),
                "probabilities": tuple(z / sum(totals) for z in totals),
                "responsibilities": tuple(q[j] * decimal_q(spec.coefficients[j][label])
                                          / totals[label] for j in range(len(q)))}


def run_suite(m, j, state, pack, error_record):
    def case(name, operation):
        j.case, state["current_case"] = name, name
        j.event("case_start")
        start = clock()
        try:
            evidence = operation()
            record = {"name": name, "status": "passed", "evidence": pack(evidence)}
        except InterruptedError:
            raise
        except Exception as error:
            record = {"name": name, "status": "failed", "error": error_record(error)}
        record["cost"] = elapsed(start)
        state["cases"].append(record)
        j.event("case_end", name=name, status=record["status"], cost=record["cost"])

    def refused(api, args, fragment, limit=SUITE_WORK, expected_used=None, **kwargs):
        budget = j.budget(m, limit)
        try:
            getattr(m, api)(*args, **kwargs, budget=budget)
        except m.ReferenceRefusal as error:
            require(fragment in str(error), "unexpected refusal reason")
            if expected_used is not None:
                require(budget.used == expected_used, "unexpected consumed work on refusal")
            return {"original_refusal": str(error), "actual_used": budget.used}
        raise AssertionError("expected ReferenceRefusal was not raised")

    def exponential(z):
        result = m.exp_negative_bounds(z, budget=j.budget(m))
        start = clock()
        with decimal_context():
            reference = (-decimal_q(z)).exp()
            evidence = decimal_point(result, reference)
        if z == 0:
            require(result == m.Bounds(F(1), F(1)), "exp zero must be exact")
        return {"comparison": evidence, "oracle_cost": elapsed(start)}

    half_step = F(1, 1 << 200)
    for name, z in (("zero", F(0)), ("half_minus", F(1, 2) - half_step),
                    ("half", F(1, 2)), ("half_plus", F(1, 2) + half_step),
                    ("third", F(1, 3)), ("one", F(1)), ("seventeen_thirds", F(17, 3)),
                    ("sixty_four", F(64)), ("max_argument", F(65536))):
        case("exp/" + name, lambda z=z: exponential(z))
    for name, value, message in (("negative", F(-1), "argument domain"),
                                 ("over_domain", F(65537), "argument domain"),
                                 ("int", 1, "expected exact Fraction"),
                                 ("float", 0.5, "expected exact Fraction"),
                                 ("bool", True, "expected exact Fraction"),
                                 ("bits", F(1, 1 << 8192), "rational bit limit")):
        case("reject_exp/" + name, lambda value=value, message=message:
             refused("exp_negative_bounds", (value,), message, expected_used=1))
    case("reject_exp/partial_budget", lambda: refused(
        "exp_negative_bounds", (F(1),), "work limit", limit=5, expected_used=5))
    j.checkpoint(state)

    duplicate = m.GaussianField(((F(0),), (F(0),)), (F(1), F(2)),
                               ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4))), F(1, 2))
    nonunit = replace(duplicate, coefficients=((F(1), F(1, 2)), (F(1, 4), F(1))))
    mixed = m.GaussianField(((F(0), F(0)), (F(1), F(-1, 2)), (F(-1, 2), F(1))),
                           (F(1), F(2), F(1, 2)),
                           ((F(1, 2), F(1, 4), F(1, 4)),
                            (F(1, 4), F(1, 2), F(1, 4)),
                            (F(1, 4), F(1, 4), F(1, 2))), F(3, 4))
    x0, x1 = (F(1, 4), F(-1, 2)), (F(-1, 4), F(1, 2))

    def exact_row(spec, label, probability, responsibility, row_masses):
        result = m.reference_row(spec, (F(1, 2),), label, budget=j.budget(m))
        for key, expected in (("gates", (F(1, 3), F(2, 3))),
                              ("probabilities", probability), ("responsibilities", responsibility)):
            require(len(result[key]) == len(expected), "reference vector shape")
            for bound, value in zip(result[key], expected):
                contained(bound, value)
        require(result["coefficient_row_masses"] == row_masses, "coefficient row masses")
        require(result["exact_simplex_rows"] == all(s == 1 for s in row_masses), "simplex flag")
        return {"exact_gates": (F(1, 3), F(2, 3)), "probabilities": probability,
                "responsibilities": responsibility}

    case("row/duplicate_exact", lambda: exact_row(
        duplicate, 0, (F(5, 12), F(7, 12)), (F(3, 5), F(2, 5)), (F(1), F(1))))
    case("row/nonunit_normalized", lambda: exact_row(
        nonunit, 1, (F(3, 8), F(5, 8)), (F(1, 5), F(4, 5)), (F(3, 2), F(5, 4))))

    def mixed_row():
        actual = m.reference_row(mixed, x0, 2, budget=j.budget(m))
        reference = oracle_row(mixed, x0, 2)
        for key in reference:
            require(len(actual[key]) == len(reference[key]), "mixed reference vector shape")
        return {key: [decimal_point(b, value) for b, value in zip(actual[key], reference[key])]
                for key in reference}
    case("row/mixed_decimal", mixed_row)

    def exact_counts():
        actual = m.reference_counts(duplicate, ((F(0),), (F(1, 2),)),
                                    (0, 1), (F(2), F(1)), budget=j.budget(m))
        expected = ((F(6, 5), F(1, 7)), (F(4, 5), F(6, 7)))
        require(actual["total_weight"] == 3 and actual["status"] == "enclosed", "raw weight")
        for j0 in range(2):
            for v in range(2):
                contained(actual["raw"][j0][v], expected[j0][v])
                contained(actual["mean"][j0][v], expected[j0][v] / 3)
        return {"exact_raw": expected, "weight": F(3)}
    case("counts/duplicate_exact", exact_counts)

    def mixed_counts():
        xs, labels, weights = (x0, x1), (0, 2), (F(2), F(1))
        actual = m.reference_counts(mixed, xs, labels, weights, budget=j.budget(m))
        shards = [m.reference_counts(mixed, (xs[i],), (labels[i],), (weights[i],),
                                    budget=j.budget(m)) for i in range(2)]
        require(actual["total_weight"] == sum(s["total_weight"] for s in shards) == 3,
                "global total weight differs")
        evidence = []
        with decimal_context():
            references = [oracle_row(mixed, xs[i], labels[i]) for i in range(2)]
            for row in range(3):
                for v in range(3):
                    merged = (sum(s["raw"][row][v].lo for s in shards),
                              sum(s["raw"][row][v].hi for s in shards))
                    bound, mean = actual["raw"][row][v], actual["mean"][row][v]
                    require((bound.lo, bound.hi) == merged, "raw shard endpoints differ")
                    require((mean.lo, mean.hi) == (merged[0] / 3, merged[1] / 3),
                            "mean must divide merged raw counts once")
                    point = sum((decimal_q(weights[i]) * references[i]["responsibilities"][row]
                                 for i in range(2) if labels[i] == v), Decimal(0))
                    evidence.append({"raw": decimal_point(bound, point),
                                     "mean": decimal_point(mean, point / Decimal(3))})
        return {"two_raw_shards_equal_full": True, "comparisons": evidence}
    case("counts/mixed_two_shards", mixed_counts)

    def zero_weight():
        budget = j.budget(m)
        result = m.reference_counts(mixed, (x0, x1), (0, 2), (F(0), F(0)), budget=budget)
        require(result["total_weight"] == 0 and result["mean"] is None
                and result["status"] == "zero_weight", "zero weight semantics")
        require(all(q.lo == q.hi == 0 for row in result["raw"] for q in row), "nonzero null counts")
        require(budget.used > 0 and "positive_taylor_term" not in budget.categories,
                "zero weight must validate inputs and skip Gaussian evaluation")
        return {"actual_used": budget.used, "mean_is_null": True}
    case("counts/zero_weight", zero_weight)

    def record_conversion():
        result = m.to_record({"q": F(3, 2), "b": m.Bounds(F(1, 3), F(2, 3))})
        require(result == {"q": {"numerator": "3", "denominator": "2"},
                           "b": {"lo": {"numerator": "1", "denominator": "3"},
                                 "hi": {"numerator": "2", "denominator": "3"}}},
                "lossless public record conversion")
        return {"exact_record": result}
    case("record/recursive_exact", record_conversion)
    j.checkpoint(state)

    bad_fields = (
        ("zero_mass", replace(duplicate, masses=(F(0), F(2))), "sign condition"),
        ("negative_mass", replace(duplicate, masses=(F(-1), F(2))), "sign condition"),
        ("nondyadic_mass", replace(duplicate, masses=(F(1, 3), F(2))), "dyadic input"),
        ("field_bits", replace(duplicate, masses=(F(1 << 256), F(2))), "input bit limit"),
        ("zero_coefficient", replace(duplicate, coefficients=((F(0), F(1)),
                                                              (F(1, 4), F(3, 4)))), "sign condition"),
        ("ragged_center", replace(duplicate, centers=((F(0),), (F(0), F(1)))), "center shape"),
        ("empty_basis", m.GaussianField((), (), (), F(1)), "basis shape"),
    )
    for name, field, message in bad_fields:
        case("reject_field/" + name, lambda field=field, message=message:
             refused("reference_row", (field, (F(0),)), message))
    case("reject_field/query_shape", lambda: refused(
        "reference_row", (duplicate, ()), "query shape"))
    case("reject_field/label_range", lambda: refused(
        "reference_row", (duplicate, (F(0),), 2), "label"))
    case("reject_field/label_bool", lambda: refused(
        "reference_row", (duplicate, (F(0),), True), "label"))
    case("reject_field/nested_partial_budget", lambda: refused(
        "reference_row", (mixed, x0, 2), "work limit", limit=50, expected_used=50))
    case("reject_counts/negative_weight", lambda: refused(
        "reference_counts", (duplicate, ((F(0),),), (0,), (F(-1),)), "sign condition"))
    case("reject_counts/sample_shape", lambda: refused(
        "reference_counts", (duplicate, ((F(0),),), (), (F(1),)), "sample shape"))
    case("reject_counts/empty_samples", lambda: refused(
        "reference_counts", (duplicate, (), (), ()), "sample shape"))
    j.case, state["current_case"] = None, None
    j.checkpoint(state)
