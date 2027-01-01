"""Independent fixed-menu moments, rational bisection, and real-H endpoints.

No candidate F, LP, or root implementation is imported. The pinned positive
series reference is used through point(), with one instance for the full run.
"""
from fractions import Fraction as F
from r381_h_positive_reference import PositiveReference, original_coefficients
from r381_h_positive_reference import ReferenceInconclusive
from r381_h_journal_audit import AuditFailure, check

Z, O = F(0), F(1)


def q(value):
    if type(value) is F:
        out = value
    else:
        if not (type(value) is list and len(value) == 2
                and all(type(x) is str and len(x) <= 2500 for x in value)):
            raise AuditFailure("canonical rational wire pair required")
        n, d = int(value[0]), int(value[1])
        if str(n) != value[0] or str(d) != value[1] or d <= 0:
            raise AuditFailure("canonical rational integer text")
        out = F(n, d)
        if (out.numerator, out.denominator) != (n, d):
            raise AuditFailure("reduced rational wire required")
    if max(abs(out.numerator).bit_length(), out.denominator.bit_length()) > 8192:
        raise AuditFailure("reference rational wire bit cap")
    return out


def band(value):
    if type(value) is not dict or set(value) != {"lo", "hi"}:
        raise AuditFailure("two-endpoint band wire")
    lo, hi = q(value["lo"]), q(value["hi"])
    if lo > hi:
        raise AuditFailure("ordered band wire")
    return lo, hi


def coefficients(case_id):
    if case_id in ("N03", "N05", "N06", "X03", "X07"):
        return "SOURCE_COEFFICIENT_REAL_LIFT", original_coefficients(
            "SOURCE_COEFFICIENT_REAL_LIFT")
    if case_id == "N04":
        return "DECLARED_RATIONAL_A_B", (F(3, 2), F(-1, 4))
    if case_id in ("N07", "X05"):
        return "DECLARED_RATIONAL_A_B", (F(2), O)
    return "DECLARED_RATIONAL_A_B", (F(2), Z)


def simplex_vertices(probabilities):
    """Independent active-bound enumeration; no greedy mass-fill routine."""
    n = len(probabilities)
    if not 1 <= n <= 4:
        raise AuditFailure("fixed reference simplex dimension")
    found = set()
    for free in range(n):
        fixed = [i for i in range(n) if i != free]
        for mask in range(1 << len(fixed)):
            point = [Z]*n
            for bit, i in enumerate(fixed):
                point[i] = probabilities[i][(mask >> bit) & 1]
            point[free] = O-sum(point, Z)
            if all(lo <= x <= hi for x, (lo, hi) in zip(point, probabilities)):
                found.add(tuple(point))
    if not found:
        raise AuditFailure("empty independent simplex")
    return tuple(sorted(found))


def extrema(probabilities, coefficients):
    vertices = simplex_vertices(probabilities)
    values = tuple(sum((p*c for p, c in zip(v, coefficients)), Z) for v in vertices)
    return min(values), max(values), vertices


class Independent:
    def __init__(self, report):
        self.report = report
        self.journal = report["independent"]
        self.journal.update(status="STARTED", root_bisections=[],
                            root_cache_requests=[], scenario_rows=[], h={})
        self.h = PositiveReference(self.journal["h"])
        self.cache = {}

    def square_root(self, value, label):
        if value in self.cache:
            index, result = self.cache[value]
            self.journal["root_cache_requests"].append(dict(label=label, index=index))
            return result
        if not (O < value <= F(4)):
            raise AuditFailure("fixed independent root domain")
        index = len(self.journal["root_bisections"])
        if index >= 3:
            raise AuditFailure("fixed independent root count")
        row = dict(index=index, label=label, radicand=value, status="STARTED",
                   steps=[], result=None)
        self.journal["root_bisections"].append(row)
        low, high = O, F(2)
        for ordinal in range(192):
            middle = (low+high)/2
            squared = middle*middle
            step = dict(index=ordinal, before=(low, high), middle=middle,
                        square=squared, status="STARTED")
            row["steps"].append(step)
            if squared < value:
                branch, low = "LOW", middle
            elif squared > value:
                branch, high = "HIGH", middle
            else:
                branch, low, high = "EXACT", middle, middle
            step.update(branch=branch, after=(low, high), status="COMPLETE")
            if low == high:
                break
        if not (low*low <= value <= high*high and high-low <= F(1, 1 << 192)):
            raise AuditFailure("independent rational root enclosure")
        result = (low, high)
        row.update(result=result, status="COMPLETE")
        self.cache[value] = (index, result)
        return result

    def moments(self, probabilities, payoffs, beta, delta, label):
        if len(self.journal["scenario_rows"]) >= 32:
            raise AuditFailure("fixed reference scenario count")
        if not (len(probabilities) == len(payoffs) > 0
                and sum(probabilities, Z) == O
                and all(p >= Z for p in probabilities) and beta >= Z and delta > Z):
            raise AuditFailure("independent finite law")
        row = dict(label=label, status="STARTED", probabilities=probabilities,
                   payoffs=payoffs, beta=beta, delta=delta)
        self.journal["scenario_rows"].append(row)
        mean = sum((p*y for p, y in zip(probabilities, payoffs)), Z)
        second = sum((p*y*y for p, y in zip(probabilities, payoffs)), Z)
        variance = sum((p*(y-mean)*(y-mean)
                        for p, y in zip(probabilities, payoffs)), Z)
        if variance != second-mean*mean:
            raise AuditFailure("independent centered moment identity")
        if beta == Z or variance == Z:
            value = (mean, mean)
        else:
            root = self.square_root(O+variance/delta, label)
            value = (mean-beta*delta*(root[1]-O),
                     mean-beta*delta*(root[0]-O))
        row.update(mean=mean, second=second, variance=variance,
                   F=value, status="COMPLETE")
        return row

    def inverse_endpoints(self, case_id, h_call, case_row):
        j = h_call["h_journal"]
        if j["mode"] != "INVERSE":
            return
        label = case_id+"."+h_call["label"]
        (r, s), (lo, hi) = j["arguments"], j["result"]["bracket"]
        target, (a, b) = coefficients(case_id)
        check(self.report, case_row,
              j["declared_spec"]["target"] == target and
              (j["declared_spec"]["a"], j["declared_spec"]["b"]) == (a, b),
              label+".reference_coefficients")
        record = dict(label=label, status="STARTED", point_indices=[],
                      point_bands=[], rhs=(r, s), returned_bracket=(lo, hi))
        case_row["independent_inverse_checks"].append(record)
        if r == s == Z or b == Z:
            expected = (Z, Z) if r == s == Z else (r/a, s/a)
            check(self.report, case_row, (lo, hi) == expected, label+".exact_inverse")
            record.update(status="CERTIFIED", method="EXACT_ZERO_OR_AFFINE")
            return
        for x, suffix in ((lo, "LOW"), (hi, "HIGH")):
            check(self.report, case_row, -4 <= x <= 4,
                  label+".bounded_reference_domain."+suffix)
            if len(self.h.journal["points"]) >= 26:
                raise AuditFailure("fixed nonlinear-history reference H point cap")
            record["point_indices"].append(len(self.h.journal["points"]))
            value = self.h.point(a, b, x, label+"."+suffix)
            record["point_bands"].append(value)
        lower_h, upper_h = record["point_bands"]
        check(self.report, case_row, lower_h[0] <= r and s <= upper_h[1],
              label+".endpoint_reference_consistency")
        if not (lower_h[1] <= r and s <= upper_h[0]):
            record.update(status="INCONCLUSIVE")
            raise ReferenceInconclusive("independent nonlinear-history H endpoints unresolved")
        record.update(status="CERTIFIED", method="INDEPENDENT_H_ENDPOINT_INEQUALITIES")
