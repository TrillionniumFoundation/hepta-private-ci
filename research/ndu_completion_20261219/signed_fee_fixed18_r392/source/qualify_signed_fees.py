"""SOURCE_ONLY fixed18 menu: independent vertex LP and rational risk references."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product as bits_product

from signed_fee_transport import FeeEvent, Transport, direct_stop_gain, transport_gain
from variance_history_types import Band, wire

Z, O = F(0), F(1)


def b(value):
    return value if type(value) is Band else Band(value, value)


def event(label, probability, gain=Z, fee=Z, discount=O):
    return FeeEvent(label, b(probability), b(discount), b(gain), b(fee))


def problem(events, beta=F(1, 4), slopes=(F(2), F(2)), advantage=Z,
            payoff=Band(F(-1, 2), F(1, 2))):
    return Transport(beta, payoff, slopes[0], slopes[1], b(advantage), tuple(events))


def input_wire(value):
    if type(value) is Transport:
        return dict(beta=wire(value.beta), payoff=wire(value.payoff),
                    slopes=wire((value.lower_slope, value.upper_slope)),
                    local_advantage=wire(value.local_advantage),
                    events=[dict(label=e.label, probability=wire(e.probability),
                                 discount=wire(e.discount), child_gain=wire(e.child_gain),
                                 extra_fee=wire(e.extra_fee)) for e in value.events])
    return wire(value)


def recipes():
    mixed = problem((event("L", F(1, 2), F(1, 4)),
                     event("R", F(1, 2), F(-1, 8))))
    valid = [
        ("C01", problem((event("L", F(1, 2), fee=F(1, 8)),
                         event("R", F(1, 2), fee=F(1, 8)))), Band(F(-1, 16), F(-1, 16))),
        ("C02", mixed, Band(F(1, 128), F(7, 128))),
        ("C03", replace(mixed, events=tuple(replace(e, extra_fee=b(F(1, 8)))
                                            for e in mixed.events)), Band(F(-7, 128), F(-1, 128))),
        ("C04", problem((event("A", O, -O, discount=Band(F(1, 2), O)),),
                         beta=Z, payoff=Band(-O, Z)), Band(F(-1, 2), F(-1, 4))),
        ("C05", problem((event("A", O, fee=F(2)),), beta=Z, slopes=(O, F(2)),
                         payoff=Band(F(-2), Z)), Band(F(-2), -O)),
        ("C06", replace(mixed, events=tuple(replace(e, probability=Band(F(1, 4), F(3, 4)))
                                            for e in mixed.events)), Band(F(-7, 256), F(23, 256))),
        ("C07", problem((event("zero", Z, F(1, 4)), event("full", O, F(-1, 8)))),
         Band(F(-1, 16), F(-1, 16))),
        ("C08", replace(mixed, beta=O), Band(F(-1, 16), F(1, 8))),
    ]
    invalid = [
        ("X01", replace(mixed, beta=F(2)), "common payoff monotonicity bound exceeded"),
        ("X02", replace(mixed, events=tuple(replace(e, probability=Band(F(3, 4), O))
                                            for e in mixed.events)), "probability box has no unit mass"),
        ("X03", replace(mixed, events=(replace(mixed.events[0], extra_fee=Band(F(-1, 8), Z)),
                                       mixed.events[1])), "negative extra fee unsupported"),
        ("X04", replace(mixed, events=(replace(mixed.events[0], discount=Band(F(-1, 2), O)),
                                       mixed.events[1])), "negative discount unsupported"),
        ("X05", replace(mixed, lower_slope=Z), "positive ordered inverse slopes required"),
        ("X06", replace(mixed, beta=True), "beta: exact Fraction required"),
        ("X07", replace(mixed, events=(mixed.events[0], replace(mixed.events[1], label="L"))),
         "duplicate fee event label"),
        ("X08", replace(mixed, events=tuple(event(str(i), F(1, 5)) for i in range(5))),
         "one to four explicit fee events required"),
    ]
    return valid, invalid


def reference_vertices(value):
    """Enumerate all box/simplex vertices; do not call the candidate's greedy LP."""
    radius = value.beta * (value.payoff.hi - value.payoff.lo)
    boxes = [((1-radius)*e.probability.lo, min(O, (1+radius)*e.probability.hi))
             for e in value.events]
    increments = []
    for e in value.events:
        products = [x*y for x in (e.discount.lo, e.discount.hi)
                    for y in (e.child_gain.lo, e.child_gain.hi)]
        increments.append((min(products)-e.extra_fee.hi, max(products)-e.extra_fee.lo))
    points, attempts = set(), 0
    for free in range(len(boxes)):
        fixed = [i for i in range(len(boxes)) if i != free]
        for sides in bits_product((0, 1), repeat=len(fixed)):
            attempts += 1
            point = [Z] * len(boxes)
            for i, side in zip(fixed, sides):
                point[i] = boxes[i][side]
            point[free] = O-sum(point, Z)
            if all(lo <= x <= hi for x, (lo, hi) in zip(point, boxes)):
                points.add(tuple(point))
    assert points
    lower = min(sum((p*d[0] for p, d in zip(point, increments)), Z) for point in points)
    upper = max(sum((p*d[1] for p, d in zip(point, increments)), Z) for point in points)
    lo = lower/(value.upper_slope if lower >= Z else value.lower_slope)
    hi = upper/(value.lower_slope if upper >= Z else value.upper_slope)
    total = Band(value.local_advantage.lo+lo, value.local_advantage.hi+hi)
    return total, dict(weights=wire(boxes), increments=wire(increments),
                       vertices=wire(sorted(points)), attempted_vertices=attempts,
                       F_difference=wire((lower, upper)), total_gain=wire(total))


def rational_risk(probabilities, payoffs, beta, delta, root, record):
    """An independent exact finite-law evaluation for a declared rational square root."""
    record.update(status="STARTED", probabilities=wire(probabilities), payoffs=wire(payoffs),
                  beta=wire(beta), delta=wire(delta), exact_root=wire(root))
    assert sum(probabilities, Z) == O and delta > Z and root >= O
    mean = sum((p*y for p, y in zip(probabilities, payoffs)), Z)
    variance = sum((p*(y-mean)**2 for p, y in zip(probabilities, payoffs)), Z)
    record.update(mean=wire(mean), variance=wire(variance))
    assert root*root == 1+variance/delta
    record["root_identity_checked"] = True
    value = mean-beta*delta*(root-1)
    record.update(value=wire(value), status="COMPLETE")
    return value


def qualify(journal):
    assert type(journal) is dict and not journal
    journal.update(schema="hepta.signed-fees.fixed18.v2", status="STARTED", rows=[],
                   calls_entered=0, calls_returned=0, expected_refusals=0,
                   current_case=None, first_error=None, reference_vertices=[],
                   exact_risk_pairs=[], reference_vertices_entered=0, reference_vertices_returned=0,
                   exact_risk_entered=0, exact_risk_returned=0,
                   h_calls=0, model_calls=0, provider_calls=0)

    def call(row, mode, value):
        inner = {}
        row["calls"].append(dict(mode=mode, input=input_wire(value), journal=inner))
        journal["calls_entered"] += 1
        result = (transport_gain(value, inner) if mode == "CONTINUE"
                  else direct_stop_gain(value[0], value[1], inner))
        journal["calls_returned"] += 1
        assert inner["status"] == "COMPLETE" and inner["calls_returned"] == 1
        assert all(inner[k] == 0 for k in ("isqrt_started", "isqrt_returned",
                                           "h_calls", "model_calls", "provider_calls", "budget_mutations"))
        return result

    def verify_continuation(row, value, result, expected):
        reference_row = dict(case=row["id"], status="STARTED", input=input_wire(value))
        journal["reference_vertices"].append(reference_row)
        journal["reference_vertices_entered"] += 1
        reference, evidence = reference_vertices(value)
        journal["reference_vertices_returned"] += 1
        reference_row.update(status="COMPLETE", **evidence)
        assert result == reference == expected
        row["expected"] = wire(expected)
        return result

    def exact_pair(row, result, payoffs, delta, root, expected):
        pair = dict(case=row["id"], status="STARTED", baseline={}, candidate={})
        journal["exact_risk_pairs"].append(pair)
        journal["exact_risk_entered"] += 1
        old = rational_risk((F(1, 2),)*2, (Z, Z), F(1, 4), delta, O, pair["baseline"])
        journal["exact_risk_returned"] += 1
        journal["exact_risk_entered"] += 1
        new = rational_risk((F(1, 2),)*2, payoffs, F(1, 4), delta, root, pair["candidate"])
        journal["exact_risk_returned"] += 1
        difference = (new-old)/2
        pair["exact_affine_H_difference"] = wire(difference)
        assert difference == expected and result.lo <= difference <= result.hi
        pair["status"] = "PASS"

    try:
        valid, invalid = recipes()
        for name, value, expected in valid:
            journal["current_case"] = name
            row = dict(id=name, status="STARTED", calls=[])
            journal["rows"].append(row)
            result = verify_continuation(row, value, call(row, "CONTINUE", value), expected)
            if name == "C01":
                exact_pair(row, result, (F(-1, 8),)*2, F(1, 16), O, F(-1, 16))
                assert F(-3, 64) > result.hi
                row["invalid_unsigned_density_lower"] = wire(F(-3, 64))
            elif name == "C02":
                exact_pair(row, result, (F(1, 4), F(-1, 8)), F(1, 16), F(5, 4), F(15, 512))
            elif name == "C03":
                exact_pair(row, result, (F(1, 8), F(-1, 4)), F(1, 16), F(5, 4), F(-17, 512))
            row["status"] = "PASS"
        journal["current_case"] = "C09"
        row = dict(id="C09", status="STARTED", calls=[])
        journal["rows"].append(row)
        left = call(row, "DIRECT_STOP", (b(F(1, 2)), b(F(1, 8))))
        right = call(row, "DIRECT_STOP", (b(Z), b(F(1, 8))))
        assert left == b(F(3, 8)) and right == b(F(-1, 8))
        root_problem = problem((event("L", F(1, 2), left, F(1, 32)),
                                event("R", F(1, 2), right, F(1, 32))))
        root_result = verify_continuation(row, root_problem, call(row, "CONTINUE", root_problem),
                                          Band(F(1, 64), F(5, 64)))
        exact_pair(row, root_result, (F(11, 32), F(-5, 32)), F(1, 9), F(5, 4), F(25, 576))
        row.update(status="PASS", scope="Two direct STOP children and one charged parent; no physical-budget qualification.")
        journal["current_case"] = "C10"
        row = dict(id="C10", status="STARTED", calls=[])
        journal["rows"].append(row)
        stop = call(row, "DIRECT_STOP", (Band(F(1, 4), F(1, 2)), Band(F(1, 8), F(3, 8))))
        assert stop == Band(F(-1, 8), F(3, 8))
        row.update(status="PASS", expected=wire(stop))
        for name, value, expected_error in invalid:
            journal["current_case"] = name
            row = dict(id=name, status="STARTED", calls=[], expected_error=expected_error)
            journal["rows"].append(row)
            try:
                call(row, "CONTINUE", value)
            except ValueError as error:
                assert str(error) == expected_error
                inner = row["calls"][0]["journal"]
                assert inner["status"] == "FAILED" and inner["calls_entered"] == 1
                assert inner["calls_returned"] == 0 and inner["lp"] == []
                assert all(inner[k] == 0 for k in ("isqrt_started", "isqrt_returned", "h_calls",
                                                   "model_calls", "provider_calls", "budget_mutations"))
                journal["expected_refusals"] += 1
                row["status"] = "PASS_EXPECTED_REFUSAL"
            else:
                raise AssertionError("required refusal did not occur: " + name)
        assert (len(journal["rows"]), journal["calls_entered"], journal["calls_returned"],
                journal["expected_refusals"]) == (18, 20, 12, 8)
        assert len(journal["reference_vertices"]) == 9 and len(journal["exact_risk_pairs"]) == 4
        assert journal["reference_vertices_entered"] == journal["reference_vertices_returned"] == 9
        assert journal["exact_risk_entered"] == journal["exact_risk_returned"] == 8
        assert sum(x["attempted_vertices"] for x in journal["reference_vertices"]) == 30
        assert sum(len(x["vertices"]) for x in journal["reference_vertices"]) == 15
        assert sum(len(c["journal"]["lp"]) for r in journal["rows"] for c in r["calls"]) == 18
        journal.update(status="PASS", current_case=None, actual_generator_admitted=False,
                       physical_fee_calibration_established=False, global_optimum_claimed=False)
        return journal
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
