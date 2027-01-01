"""Independent direct-event reference; no candidate import, polynomial or comparison."""
from fractions import Fraction as Q
from math import isqrt

PRECISION = 160
MAX_MOMENT_CALLS = 226
MAX_ISQRT_CALLS = 170
MAX_STORED_BITS = 4096


class ReferenceUnresolved(ArithmeticError):
    pass


class ReferenceWork:
    def __init__(self):
        self.moment_calls = 0
        self.moment_completed = 0
        self.isqrt_started = 0
        self.isqrt_completed = 0
        self.maximum_stored_integer_bits = 0

    def keep(self, value):
        if type(value) is Q:
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        elif type(value) is int:
            bits = abs(value).bit_length()
        else:
            raise TypeError("exact reference scalar required")
        if bits > MAX_STORED_BITS:
            raise ReferenceUnresolved("reference stored-scalar bit cap")
        self.maximum_stored_integer_bits = max(self.maximum_stored_integer_bits, bits)
        return value

    def counts(self):
        return dict(moment_calls=self.moment_calls, moment_completed=self.moment_completed,
                    isqrt_started=self.isqrt_started,
                    isqrt_completed=self.isqrt_completed,
                    maximum_stored_integer_bits=self.maximum_stored_integer_bits)


def direct_moments(case, t, work):
    if type(t) is not Q or not 0 <= t <= 1:
        raise ValueError("reference control in closed unit interval")
    if work.moment_calls >= MAX_MOMENT_CALLS:
        raise ReferenceUnresolved("reference moment-call cap")
    work.moment_calls += 1
    p = [e["probability"] for e in case["events"]]
    values = [work.keep(e["c"] + e["b"]*t - e["a"]*t*t) for e in case["events"]]
    slopes = [work.keep(e["b"] - 2*e["a"]*t) for e in case["events"]]
    mean = work.keep(sum((w*y for w, y in zip(p, values)), Q(0)))
    variance = work.keep(sum((w*(y-mean)**2 for w, y in zip(p, values)), Q(0)))
    mean_prime = work.keep(sum((w*g for w, g in zip(p, slopes)), Q(0)))
    variance_prime = work.keep(2*sum((w*(y-mean)*(g-mean_prime)
                                    for w, y, g in zip(p, values, slopes)), Q(0)))
    if variance < 0:
        raise AssertionError("centered reference variance negative")
    work.moment_completed += 1
    return dict(t=t, event_values=values, event_slopes=slopes, mean=mean,
                variance=variance, mean_prime=mean_prime, variance_prime=variance_prime)


def root_interval(radical, work, journal, label):
    if type(radical) is not Q or radical < 1:
        raise ValueError("reference radical at least one")
    if work.isqrt_started >= MAX_ISQRT_CALLS:
        raise ReferenceUnresolved("reference integer-root cap")
    scale = 1 << PRECISION
    numerator = work.keep(radical.numerator * scale * scale)
    denominator = work.keep(radical.denominator)
    quotient = work.keep(numerator // denominator)
    row = dict(label=label, radical=radical, precision=PRECISION, status="STARTED",
               scaled_numerator=str(numerator), denominator=str(denominator),
               floored_integer_radicand=str(quotient), integer_root=None)
    journal["radicals"].append(row)
    work.isqrt_started += 1
    k = isqrt(quotient)
    work.isqrt_completed += 1
    work.keep(k)
    row["integer_root"] = str(k)
    exact = k*k*denominator == numerator
    if not k*k*denominator <= numerator < (k+1)*(k+1)*denominator:
        raise AssertionError("independent integer-root inequalities")
    lo, hi = Q(k, scale), Q(k if exact else k+1, scale)
    row.update(status="COMPLETE", integer_root=str(k), exact=exact, lo=lo, hi=hi)
    return lo, hi


def score(case, t, work, journal, label):
    row = direct_moments(case, t, work)
    beta, delta = case["beta"], case["delta"]
    radical = work.keep(1 + row["variance"]/delta)
    if beta == 0:
        lo = hi = row["mean"]
        root = None
    else:
        root = root_interval(radical, work, journal, label)
        lo = work.keep(row["mean"] + beta*delta*(1-root[1]))
        hi = work.keep(row["mean"] + beta*delta*(1-root[0]))
    row.update(radical=radical, root_interval=root, value_interval=(lo, hi), label=label)
    return row


def interval_sign(lo, hi):
    if lo > hi:
        raise AssertionError("reversed reference interval")
    if lo > 0:
        return 1
    if hi < 0:
        return -1
    if lo == hi == 0:
        return 0
    raise ReferenceUnresolved("160-bit reference interval did not resolve sign")


def derivative(case, t, work, journal, label):
    row = score(case, t, work, journal, label)
    a = row["mean_prime"]
    b = work.keep(case["beta"]*row["variance_prime"]/2)
    if b == 0:
        lo = hi = a
    else:
        root_lo, root_hi = row["root_interval"]
        values = (work.keep(a-b/root_lo), work.keep(a-b/root_hi))
        lo, hi = min(values), max(values)
    row.update(derivative_interval=(lo, hi), derivative_sign=interval_sign(lo, hi),
               beta_variance_prime_over_two=b)
    return row


def compare_rows(left, right):
    if (left["mean"], left["variance"]) == (right["mean"], right["variance"]):
        return dict(sign=0, reason="IDENTICAL_DIRECT_MOMENTS", interval=(Q(0), Q(0)))
    lo = left["value_interval"][0] - right["value_interval"][1]
    hi = left["value_interval"][1] - right["value_interval"][0]
    return dict(sign=interval_sign(lo, hi), reason="STRICT_OR_POINT_INTERVAL",
                interval=(lo, hi))


def analytic_expectation(case):
    e, n, kind = case["events"], 1 << case["grid_bits"], case["reference_mode"]
    if kind == "ONE_QUADRATIC":
        if len(e) != 1 or e[0]["probability"] != 1 or e[0]["a"] <= 0:
            raise AssertionError("single concave quadratic analytic contract")
        critical = e[0]["b"]/(2*e[0]["a"])
        if not 0 < critical < 1:
            raise AssertionError("interior quadratic analytic contract")
        k = (critical.numerator*n)//critical.denominator
        candidates = [k, k+1]
        distances = [(Q(j, n)-critical)**2 for j in candidates]
        chosen = min(zip(distances, candidates))[1]
        return dict(kind=kind, critical=critical, candidates=candidates,
                    squared_distances=distances, allowed_indices=[chosen])
    if kind in ("ONE_INCREASING", "ONE_DECREASING"):
        expected_sign = 1 if kind == "ONE_INCREASING" else -1
        if len(e) != 1 or e[0]["probability"] != 1 or e[0]["a"] != 0:
            raise AssertionError("single linear analytic contract")
        if e[0]["b"]*expected_sign <= 0:
            raise AssertionError("strict linear direction")
        return dict(kind=kind, allowed_indices=[n if expected_sign > 0 else 0])
    if kind == "ALL_CONSTANT":
        if any(v["a"] != 0 or v["b"] != 0 for v in e):
            raise AssertionError("constant-law analytic contract")
        return dict(kind=kind, all_grid_indices_are_optimal=True)
    if kind == "EQUAL_MEAN_RISK_MIN":
        if (len(e) != 2 or case["beta"] <= 0
                or any(v["probability"] != Q(1, 2) or v["a"] != 0 for v in e)
                or e[0]["b"] == 0 or e[0]["b"] != -e[1]["b"]):
            raise AssertionError("constant-mean opposite-slope analytic contract")
        critical = (e[1]["c"]-e[0]["c"])/(2*e[0]["b"])
        index = critical*n
        if not 0 <= critical <= 1 or index.denominator != 1:
            raise AssertionError("risk minimum exactly on frozen grid")
        return dict(kind=kind, critical=critical, constant_mean=(e[0]["c"]+e[1]["c"])/2,
                    variance_factor=e[0]["b"]**2, allowed_indices=[index.numerator])
    raise ValueError("unknown analytic reference mode")


def global_check(case, work, journal):
    n, selected = 1 << case["grid_bits"], case["expected_grid_index"]
    record = dict(status="STARTED", selected_index=selected, points=[], comparisons=[])
    journal["global_check"] = record
    if case["reference_mode"] != "EXHAUSTIVE":
        proof = analytic_expectation(case)
        record["proof"] = proof
        if not proof.get("all_grid_indices_are_optimal", False):
            if selected not in proof["allowed_indices"]:
                raise AssertionError("frozen index contradicts independent analytic proof")
        for i, t in enumerate(case["global_points"]):
            record["current_point"] = i
            record["points"].append(score(case, t, work, journal, "global:"+str(i)))
        record.update(status="COMPLETE", mode="ANALYTIC_FULL_GRID",
                      full_grid_enumerated=False)
        return record
    if n not in (8, 16):
        raise ValueError("only fixed small-grid exhaustive reference")
    expected = case["expected_maximizers"]
    if selected not in expected:
        raise AssertionError("selected index absent from frozen exhaustive maxima")
    for j in range(n+1):
        record["current_point"] = j
        record["points"].append(score(case, Q(j, n), work, journal, "grid:"+str(j)))
    points = record["points"]
    for j, row in enumerate(points):
        relation = compare_rows(points[selected], row)
        record["comparisons"].append(dict(other_index=j, **relation))
        if relation["sign"] != (0 if j in expected else 1):
            raise AssertionError("exhaustive strict-band global expectation")
    record.update(status="COMPLETE", mode="EXHAUSTIVE_DIRECT_EVENTS",
                  full_grid_enumerated=True, maximizers=expected)
    return record


def refusal_fact(case):
    e, label = case["events"], case["refusal_fact"]
    if label == "BETA_WIDTH":
        value = case["beta"]*(case["upper"]-case["lower"])
        ok, facts = value > 1, dict(beta_width=value)
    elif label == "NEGATIVE_A":
        values = [v["a"] for v in e]
        ok, facts = any(a < 0 for a in values), dict(a=values)
    elif label == "UNNORMALIZED":
        value = sum((v["probability"] for v in e), Q(0))
        ok, facts = value != 1, dict(probability_sum=value)
    elif label == "HIDDEN_INTERIOR_PEAK":
        v = e[0]
        endpoints = (v["c"], v["c"]+v["b"]-v["a"])
        critical = v["b"]/(2*v["a"])
        peak = v["c"]+v["b"]*critical-v["a"]*critical*critical
        ok = (0 < critical < 1 and all(case["lower"] <= y <= case["upper"]
                                      for y in endpoints) and peak > case["upper"])
        facts = dict(endpoints=endpoints, critical=critical, peak=peak)
    elif label == "BOOL_GRID":
        ok, facts = type(case["grid_bits"]) is bool, dict(grid_type="bool")
    else:
        raise ValueError("unknown fixed refusal fact")
    if not ok:
        raise AssertionError("negative menu premise not true")
    return dict(kind=label, facts=facts)
