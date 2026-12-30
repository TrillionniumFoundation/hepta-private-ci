"""Independent rational polygon clipping and 110-digit arithmetic; no candidate imports."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import struct

parser = argparse.ArgumentParser()
parser.add_argument("--run", type=Path, required=True)
args = parser.parse_args()
HERE = Path(__file__).resolve().parent
inputs = json.loads((HERE / "INPUTS.json").read_text())
records = {}
for mode in ("continuum", "finite"):
    directory = args.run / mode
    seal = json.loads((directory / "SEAL.json").read_text())
    if seal["sealed_before_reference_import"] is not True:
        raise RuntimeError("candidate not sealed")
    for name, pin in seal["files"].items():
        raw = (directory / name).read_bytes()
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise RuntimeError("candidate output changed: " + name)
        if name.endswith(".returned.json"):
            value = json.loads(raw)
            key = mode, value["case"], value["kind"]
            if key in records:
                raise RuntimeError("duplicate retained call")
            records[key] = value


def polygon(support, box):
    values = [(x, x * x) for x in sorted(set(support))]
    a, b, c, d = box
    if a > b or c > d:
        return []
    for p, q, r in ((1, 0, -a), (-1, 0, b), (0, 1, -c), (0, -1, d)):
        if not values:
            return []
        out = []
        previous = values[-1]
        before = p * previous[0] + q * previous[1] + r
        for current in values:
            after = p * current[0] + q * current[1] + r
            if (before >= 0) != (after >= 0):
                ratio = before / (before - after)
                out.append(tuple(previous[k] + ratio * (current[k] - previous[k]) for k in (0, 1)))
            if after >= 0:
                out.append(current)
            previous, before = current, after
        values = out
    return list(dict.fromkeys(values))


def decimal(value):
    if isinstance(value, Decimal):
        return value
    ratio = Fraction(value)
    return Decimal(ratio.numerator) / Decimal(ratio.denominator)


def ratio(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def constant(word):
    return decimal(Fraction(*struct.unpack(">d", bytes.fromhex(word))[0].as_integer_ratio()))


class Reference:
    def __init__(self):
        self.beta = constant("3fb999999999999a")
        self.rho = constant("3f947ae147ae147b")
        self.lam = constant("3f747ae147ae147b")
        self.C = 1 / (1 + self.rho - self.lam)
        self.tol = Decimal(inputs["containment_tolerance"])
        self.slack = Decimal(inputs["directed_slack"])
        self.strict = Decimal(inputs["strict_width_threshold"])
        self.checks = []
        self.inverse_calls = self.h_calls = self.bisections = 0
        self.direct = []
        self.trees = []

    def check(self, case, condition, passed, details=None):
        self.checks.append({"case": case, "condition": condition, "passed": bool(passed), "details": details})

    def h(self, value):
        self.h_calls += 1
        return (1 + self.rho) * value + self.lam * ((value.exp() + (-value).exp()) / 2).ln()

    def inverse(self, target):
        self.inverse_calls += 1
        lo, hi = Decimal(-4), Decimal(0)
        if not self.h(lo) <= target <= self.h(hi):
            raise ValueError("reference target outside the fixed inverse domain")
        if target == 0:
            return hi
        for _ in range(320):
            mid = (lo + hi) / 2
            if self.h(mid) < target:
                lo = mid
            else:
                hi = mid
            self.bisections += 1
        return (lo + hi) / 2

    def phi(self, mean, second):
        if isinstance(mean, Fraction) and isinstance(second, Fraction):
            variance = decimal(second - mean * mean)
        else:
            mean, second = decimal(mean), decimal(second)
            variance = second - mean * mean
            if -Decimal("1e-100") < variance < 0:
                variance = Decimal(0)
        if variance < 0:
            raise ArithmeticError("independent feasible variance is negative")
        return decimal(mean) - self.beta * ((1 + variance).sqrt() - 1)

    def bounds(self, mode, support, box, fee):
        if mode == "finite":
            vertices = polygon(support, box)
            if not vertices:
                return None
            values = [self.phi(x, y) for x, y in vertices]
            lower, upper = min(values), max(values)
            for left, right in zip(vertices, vertices[1:] + vertices[:1]):
                midpoint = tuple((left[i] + right[i]) / 2 for i in (0, 1))
                value = self.phi(*midpoint)
                if not lower - self.tol <= value <= upper + self.tol:
                    raise AssertionError("independent edge midpoint exceeds claimed extrema")
        else:
            a, b = max(Fraction(-4), box[0]), min(Fraction(0), box[1])
            c, d = max(Fraction(0), box[2]), min(Fraction(16), box[3])
            end = min(b, -c / 4)
            if a > b or c > d or a > end or end * end > d:
                return None
            lower = self.phi(a, min(d, -4 * a)) if a * a <= d else -decimal(d).sqrt()
            upper = self.phi(end, max(c, end * end))
            vertices = None
        lo_fee, hi_fee = max(Fraction(0), fee[0]), min(Fraction(1, 32), fee[1])
        rhs = lower - decimal(hi_fee), upper - decimal(lo_fee)
        return {"phi": (lower, upper), "rhs": rhs,
                "value": (self.inverse(rhs[0]), self.inverse(rhs[1])), "vertices": vertices}

    def interval(self, case, label, observed, lower, upper):
        scale = Decimal(2) ** observed["denominator_bits"]
        lo, hi = Decimal(observed["lo_units"]) / scale, Decimal(observed["hi_units"]) / scale
        self.check(case, label + " outward enclosure", lo <= lower + self.tol and hi >= upper - self.tol and lo <= hi)
        self.check(case, label + " directed slack", abs(lo - lower) <= self.slack and abs(hi - upper) <= self.slack)
        return lo, hi

    def backup(self, case, observed, expected):
        self.interval(case, "phi minimum", observed["phi_min"], expected["phi"][0], expected["phi"][0])
        self.interval(case, "phi maximum", observed["phi_max"], expected["phi"][1], expected["phi"][1])
        self.interval(case, "rhs", observed["rhs"], *expected["rhs"])
        return self.interval(case, "backup", observed["value"], *expected["value"])

    def direct_cases(self):
        for spec in inputs["direct_cases"]:
            case = spec["id"]
            support, box, fee = (tuple(map(Fraction, spec[key])) for key in ("support", "box", "fee"))
            vertices = polygon(support, box)
            self.check(case, "frozen feasibility versus independent clipping", bool(vertices) == spec["compatible"])
            finite = records[("finite", case, "backup")]
            self.check(case, "actual finite status", finite["attempt"]["status"] == ("COMPLETE" if vertices else "EMPTY_MOMENT_SET"))
            if not vertices:
                self.check(case, "empty support rejected before inverse", finite["result"] is None and finite["attempt"]["categories"]["inverse_entries"] == 0)
                continue
            if finite["result"] is None:
                continue
            extrema = finite["result"]["backup"]["finite_moment_set"]
            left, right = min(x for x, _ in vertices), max(x for x, _ in vertices)
            high_left = max(y for x, y in vertices if x == left)
            low_right = min(y for x, y in vertices if x == right)
            self.check(case, "exact finite extrema geometry", (ratio(extrema["minimum_mean"]), ratio(extrema["maximum_mean"]),
                ratio(extrema["second_at_phi_min"]), ratio(extrema["second_at_phi_max"])) == (left, right, high_left, low_right))
            self.check(case, "full ordered support retained", [ratio(v) for v in extrema["ordered_child_critics"]] == list(support))
            numerical = {}
            for mode in ("continuum", "finite"):
                record = records[(mode, case, "backup")]
                self.check(case, mode + " complete", record["failure"] is None and record["attempt"]["status"] == "COMPLETE")
                if record["result"] is None:
                    continue
                expected = self.bounds(mode, support, box, fee)
                numerical[mode] = self.backup(case + ":" + mode, record["result"]["backup"], expected)
            if len(numerical) == 2:
                old, new = numerical["continuum"], numerical["finite"]
                self.check(case, "finite enclosure is a subset up to rounding", new[0] >= old[0] - self.tol and new[1] <= old[1] + self.tol)
                old_width, new_width = old[1] - old[0], new[1] - new[0]
                self.direct.append({"case": case, "continuum_width": str(old_width), "finite_width": str(new_width),
                                    "strict_reduction": old_width - new_width > self.strict})

    def tree(self, mode, spec):
        case = spec["id"]
        record = records[(mode, case, "residual")]
        self.check(case, mode + " residual completed", record["result"] is not None and record["failure"] is None)
        if record["result"] is None:
            return
        result = record["result"]
        policy = result["policy"]
        self.check(case, mode + " fixed expected policy", policy == spec["expected_" + ("original" if mode == "continuum" else "finite") + "_policy"])
        self.check(case, mode + " explicit result namespace", result["schema"] == (
            "hepta.complete-critic-residual-bounds.v1" if mode == "continuum" else "hepta.complete-critic-finite-support-residual-bounds.v1"))
        values = {}
        def solve(index):
            node = spec["nodes"][index]
            critic = decimal(node["critic"])
            if not node["actions"]:
                lo, hi = map(decimal, node["terminal"])
                value = {"plus": max(Decimal(0), hi - critic), "minus": max(Decimal(0), critic - lo),
                         "optimal": (lo + hi) / 2, "policy": (lo + hi) / 2}
            else:
                alternatives = []
                for ordinal, action in enumerate(node["actions"]):
                    children = [solve(k) for k in action["children"]]
                    support = tuple(Fraction(spec["nodes"][k]["critic"]) for k in action["children"])
                    box, fee = tuple(map(Fraction, action["box"])), tuple(map(Fraction, action["fee"]))
                    expected = self.bounds(mode, support, box, fee)
                    self.backup(case + ":" + mode + f":node{index}:action{ordinal}",
                                result["nodes"][index]["actions"][ordinal]["backup"], expected)
                    probabilities = tuple(map(Fraction, action["probabilities"]))
                    mean = sum(p * x for p, x in zip(probabilities, support))
                    second = sum(p * x * x for p, x in zip(probabilities, support))
                    self.check(case, mode + f" true critic moments inside action {index}/{ordinal}",
                        sum(probabilities) == 1 and all(p >= 0 for p in probabilities)
                        and box[0] <= mean <= box[1] and box[2] <= second <= box[3])
                    actual = {}
                    for kind in ("optimal", "policy"):
                        xs = [c[kind] for c in children]
                        mu = sum(decimal(p) * x for p, x in zip(probabilities, xs))
                        s = sum(decimal(p) * x * x for p, x in zip(probabilities, xs))
                        actual[kind] = self.inverse(self.phi(mu, s) - decimal(fee[0]))
                    alternatives.append({"lower": expected["value"][0], "upper": expected["value"][1],
                        "plus": max(c["plus"] for c in children), "minus": max(c["minus"] for c in children), **actual})
                selected = alternatives[policy[index]]
                value = {"plus": min(Decimal(4), max(Decimal(0), max(a["upper"] - critic + self.C * a["plus"] for a in alternatives))),
                    "minus": min(Decimal(4), max(Decimal(0), critic - selected["lower"] + self.C * selected["minus"])),
                    "optimal": max(a["optimal"] for a in alternatives), "policy": selected["policy"]}
            values[index] = value
            observed = result["nodes"][index]
            self.interval(case + ":" + mode, f"node{index} E plus", observed["E_plus"], Decimal(0), value["plus"])
            self.interval(case + ":" + mode, f"node{index} E minus", observed["E_minus"], Decimal(0), value["minus"])
            scale = Decimal(2) ** 256
            low, high = Decimal(observed["policy_lower_units"]) / scale, Decimal(observed["optimal_upper_units"]) / scale
            gap = Decimal(observed["root_or_subtree_regret_upper_units"]) / scale
            self.check(case, mode + f" node{index} true finite law enclosed", low <= value["policy"] + self.tol
                and high >= value["optimal"] - self.tol and gap >= value["optimal"] - value["policy"] - self.tol)
            return value
        root = solve(0)
        self.trees.append({"case": case, "mode": mode, "policy": policy, "actual_root_policy_value": str(root["policy"]),
            "actual_root_optimal_value": str(root["optimal"]), "reported_root_regret_bound": str(Decimal(result["regret_upper_units"]) / (Decimal(2) ** 256))})

    def refusals(self):
        expected = {("R01", "reject"): "UNKNOWN_INPUT", ("R02", "reject"): "INPUT_REJECTED",
                    ("R03", "reject"): "EMPTY_MOMENT_SET", ("R04", "late"): "TIMED_OUT",
                    ("R04", "persistent"): "TIMED_OUT", ("R05", "work_cap"): "WORK_LIMIT"}
        for (case, kind), status in expected.items():
            r = records[("finite", case, kind)]
            self.check(case, kind + " expected status", r["attempt"]["status"] == status)
            self.check(case, kind + " no partial output", r["result"] is None and r["failure"] is not None
                and all(r["failure"][k] is None for k in ("root", "policy", "gap")))
            self.check(case, kind + " no inverse", r["attempt"]["categories"]["inverse_entries"] == 0)
        self.check("R04", "shared persistent expiry has no new work", records[("finite", "R04", "persistent")]["attempt"]["attempted_units"] == 0)
        self.check("R05", "449th attempted work retained", records[("finite", "R05", "work_cap")]["attempt"]["categories"]["finite_extrema_segments"] == 449)


with localcontext() as context:
    context.prec = inputs["reference_decimal_digits"]
    ref = Reference()
    ref.check("GLOBAL", "exact retained call counts", sum(k[0] == "continuum" for k in records) == 35
              and sum(k[0] == "finite" for k in records) == 52)
    for (mode, case, kind), r in records.items():
        a = r["attempt"]
        ref.check(case, mode + ":" + kind + " attempted accounting", a["attempted_units"] == sum(a["categories"].values())
            and a["total_limit"] == 8192 and a["arithmetic_retention_error"] is None)
        ref.check(case, mode + ":" + kind + " unchanged authority", a["authority"] == "DENY_ALL" and a["actual_host_fee"] is None)
        if r["result"] is not None:
            ref.check(case, mode + ":" + kind + " no invented coverage", r["result"]["authority"] == "DENY_ALL"
                and r["result"]["actual_host_fee"] is None and r["result"]["natural_population_coverage"] is None)
    ref.direct_cases()
    for spec in inputs["trees"]:
        for mode in ("continuum", "finite"):
            ref.tree(mode, spec)
    ref.refusals()
    choices = {x["mode"]: Decimal(x["actual_root_policy_value"]) for x in ref.trees if x["case"] == "T02"}
    ref.check("T02", "improved actual fixed-law choice", choices["finite"] > choices["continuum"] + ref.strict)
    output = {"schema": "hepta.finite-child-extrema-independent-result.v1",
        "passed": all(x["passed"] for x in ref.checks), "checks": len(ref.checks),
        "checks_passed": sum(x["passed"] for x in ref.checks), "failed_checks": [x for x in ref.checks if not x["passed"]],
        "direct_compatible": len(ref.direct), "strict_width_reductions": sum(x["strict_reduction"] for x in ref.direct),
        "direct_comparisons": ref.direct, "tree_comparisons": ref.trees,
        "T02_actual_value_gain": str(choices["finite"] - choices["continuum"]),
        "reference_work": {"decimal_digits": context.prec, "inverse_calls": ref.inverse_calls,
                           "h_evaluations": ref.h_calls, "bisection_steps": ref.bisections},
        "native_runs": 0, "model_forwards": 0, "training_runs": 0,
        "natural_population_coverage": None, "actual_host_fee": None, "authority": "DENY_ALL"}
    with (args.run / "REFERENCE_CHECKS.jsonl").open("x") as stream:
        for row in ref.checks:
            line = json.dumps(row, sort_keys=True) + "\n"
            if len(line.encode()) > 262144:
                raise RuntimeError("reference record bound")
            stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())
    with (args.run / "REFERENCE_RESULT.json").open("x") as stream:
        json.dump(output, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({k: v for k, v in output.items() if k not in ("direct_comparisons", "tree_comparisons")}, sort_keys=True))
    raise SystemExit(0 if output["passed"] else 1)
