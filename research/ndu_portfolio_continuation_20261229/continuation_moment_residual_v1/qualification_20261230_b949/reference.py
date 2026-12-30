"""Independent Decimal cross-check. No imports from candidate arithmetic."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import struct
import time

HERE = Path(__file__).resolve().parent
WORDS = {"delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4010000000000000", "rate": "3fa0000000000000"}
TOLERANCE = Decimal("1e-70")
ENCLOSURE_SLACK = Decimal("1e-45")


def decimal_fraction(value):
    q = Fraction(value)
    return Decimal(q.numerator) / Decimal(q.denominator)


def constant(word):
    n, d = struct.unpack(">d", bytes.fromhex(word))[0].as_integer_ratio()
    return Decimal(n) / Decimal(d)


class Reference:
    def __init__(self):
        self.rho, self.lam, self.beta = (constant(WORDS[k]) for k in ("rho", "lambda", "beta"))
        self.C = 1 / (1 + self.rho - self.lam)
        self.inverse_calls = self.bisection_steps = self.h_evaluations = 0
        self.checks = []

    def h(self, value):
        self.h_evaluations += 1
        return (1 + self.rho) * value + self.lam * ((value.exp() + (-value).exp()) / 2).ln()

    def inverse(self, target):
        self.inverse_calls += 1
        if target == 0:
            return Decimal(0)
        low, high = Decimal(-4), Decimal(0)
        if not self.h(low) <= target <= self.h(high):
            raise ValueError("reference target outside the fixed inverse domain")
        for _ in range(280):
            mid = (low + high) / 2
            if self.h(mid) < target:
                low = mid
            else:
                high = mid
            self.bisection_steps += 1
        return (low + high) / 2

    def phi(self, values, probabilities):
        mean = sum(p * x for p, x in zip(probabilities, values))
        second = sum(p * x * x for p, x in zip(probabilities, values))
        variance = second - mean * mean
        if variance < 0 and abs(variance) < Decimal("1e-90"):
            variance = Decimal(0)
        if variance < 0:
            raise ArithmeticError("reference finite law has negative variance")
        return mean - self.beta * ((1 + variance).sqrt() - 1)

    def check(self, case, condition, ok, observed=None):
        self.checks.append({"case": case, "condition": condition, "passed": bool(ok), "observed": observed})

    def interval(self, case, label, interval, lower, upper):
        scale = Decimal(2) ** interval["denominator_bits"]
        lo, hi = Decimal(interval["lo_units"]) / scale, Decimal(interval["hi_units"]) / scale
        self.check(case, label + " enclosure", lo <= lower + TOLERANCE and hi >= upper - TOLERANCE and lo <= hi,
            {"candidate_lower": str(lo), "reference_lower": str(lower), "candidate_upper": str(hi), "reference_upper": str(upper)})
        self.check(case, label + " directed slack", abs(lo - lower) <= ENCLOSURE_SLACK and abs(hi - upper) <= ENCLOSURE_SLACK)

    def backup_cases(self, records):
        one = Decimal(1)
        phis = {"P01": (Decimal(0), Decimal(0)), "P02": (Decimal(-4), Decimal(-4)),
            "P03": (Decimal(-1), Decimal(-1)), "P04": (Decimal(-4), Decimal(0)),
            "P05": (-Decimal(2).sqrt(), Decimal(0)), "P06": (Decimal(-2), -one - self.beta),
            "P07": (Decimal(-4), Decimal(0)), "P08": (-one / 3, -one / 3)}
        fees = {key: (Decimal(0), Decimal(0)) for key in phis}
        for key in ("P04", "P07"):
            fees[key] = (Decimal(0), one / 32)
        fees["P03"], fees["P08"] = (one / 32, one / 32), (one / 96, one / 96)
        for case, (lo, hi) in phis.items():
            record = records[(case, "backup")]
            if record["result"] is None:
                self.check(case, "candidate returned complete backup", False, record["failure"])
                continue
            value = record["result"]["backup"]
            self.interval(case, "phi minimum", value["phi_min"], lo, lo)
            self.interval(case, "phi maximum", value["phi_max"], hi, hi)
            rhs_lo, rhs_hi = lo - fees[case][1], hi - fees[case][0]
            self.interval(case, "right hand side", value["rhs"], rhs_lo, rhs_hi)
            self.interval(case, "backup", value["value"], self.inverse(rhs_lo), self.inverse(rhs_hi))
            kind = "negative_square_root" if case in ("P05", "P06") else "rational"
            self.check(case, "declared lower-bound branch", value["moment_set"]["A"]["kind"] == kind)

    def tree_case(self, case, spec, policy, record):
        if record["result"] is None:
            self.check(case, "candidate returned complete residual", False, record["failure"])
            return
        result = record["result"]
        self.check(case, "complete prescribed policy", result["policy"] == policy)
        self.check(case, "all nodes present", len(result["nodes"]) == len(spec["nodes"]))
        values = {}

        def solve(index):
            if index in values:
                return values[index]
            node = spec["nodes"][index]
            critic = decimal_fraction(node["critic"])
            if not node["actions"]:
                low, high = (decimal_fraction(x) for x in node["terminal"])
                actual = (low + high) / 2
                row = {"plus": max(Decimal(0), high - critic), "minus": max(Decimal(0), critic - low),
                    "optimal": actual, "policy": actual, "critic": critic}
            else:
                actions = []
                for action in node["actions"]:
                    children = [solve(k) for k in action["children"]]
                    probabilities = [decimal_fraction(x) for x in action["probabilities"]]
                    fee = decimal_fraction(action["fee"][0])
                    q = self.inverse(self.phi([c["critic"] for c in children], probabilities) - fee)
                    opt = self.inverse(self.phi([c["optimal"] for c in children], probabilities) - fee)
                    pi = self.inverse(self.phi([c["policy"] for c in children], probabilities) - fee)
                    actions.append({"q": q, "optimal": opt, "policy": pi,
                        "plus": max(c["plus"] for c in children), "minus": max(c["minus"] for c in children)})
                selected = actions[policy[index]]
                row = {"plus": min(Decimal(4), max(Decimal(0), max(a["q"] - critic + self.C * a["plus"] for a in actions))),
                    "minus": min(Decimal(4), max(Decimal(0), critic - selected["q"] + self.C * selected["minus"])),
                    "optimal": max(a["optimal"] for a in actions), "policy": selected["policy"], "critic": critic}
            values[index] = row
            return row

        solve(0)
        scale = Decimal(2) ** 256
        for index, ref in values.items():
            row = result["nodes"][index]
            self.interval(case, f"node {index} E plus", row["E_plus"], Decimal(0), ref["plus"])
            self.interval(case, f"node {index} E minus", row["E_minus"], Decimal(0), ref["minus"])
            low, high = Decimal(row["policy_lower_units"]) / scale, Decimal(row["optimal_upper_units"]) / scale
            gap = Decimal(row["root_or_subtree_regret_upper_units"]) / scale
            self.check(case, f"node {index} actual finite-law values enclosed", low <= ref["policy"] + TOLERANCE
                and high >= ref["optimal"] - TOLERANCE and gap >= ref["optimal"] - ref["policy"] - TOLERANCE)
        if case == "P12":
            self.check(case, "non-topological two-level tree", [x["level"] for x in result["nodes"]] == [0, 1, 2, 1])
            self.check(case, "exactly two actual backup entries", record["attempt"]["categories"]["inverse_entries"] == 2)
        if case in ("P09", "P16"):
            self.check(case, "no padded inverse at single leaf", record["attempt"]["categories"]["inverse_entries"] == 0)
        if case == "P16":
            self.check(case, "full-domain regret cap", result["regret_upper_units"] == str(4 * (1 << 256)))


def execute(root):
    start = time.monotonic()
    seal = json.loads((root / "CANDIDATE_SEAL.json").read_text())
    if not seal["sealed_before_reference_import"]:
        raise RuntimeError("candidate was not sealed first")
    for name, expected in seal["files"].items():
        raw = (root / name).read_bytes()
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise RuntimeError("candidate seal mismatch: " + name)
    calls = [json.loads((root / name).read_text()) for name in sorted(seal["files"]) if name.endswith(".returned.json")]
    records = {(x["case"], x["call"]): x for x in calls}
    frozen = json.loads((HERE / "INPUTS.json").read_text())
    summary = json.loads((root / "CANDIDATE_SUMMARY.json").read_text())
    with localcontext() as context:
        context.prec = 100
        ref = Reference()
        ref.check("GLOBAL", "41 distinct public calls", len(calls) == len(records) == 41)
        ref.check("GLOBAL", "17 candidate inverse entries", summary["inverse_entries"] == 17)
        ref.check("GLOBAL", "17 positive nodes plus one late partial node", summary["completed_nodes"] == 18)
        for record in calls:
            case, attempt = record["case"], record["attempt"]
            ref.check(case, "retained actual Attempt", attempt["arithmetic_retention_error"] is None)
            ref.check(case, "attempt default-deny and unknown cost", attempt["authority"] == "DENY_ALL" and attempt["actual_host_fee"] is None)
            if case.startswith("P"):
                ref.check(case, "public call completed", attempt["status"] == "COMPLETE" and record["failure"] is None and record["result"] is not None)
                if record["result"] is not None:
                    r = record["result"]
                    ref.check(case, "output default-deny and no invented natural coverage", r["authority"] == "DENY_ALL"
                        and r["actual_host_fee"] is None and r["natural_population_coverage"] is None)
                    if "profile_words" in r:
                        ref.check(case, "exact frozen binary64 profile", r["profile_words"] == WORDS)
                    if record["call"].startswith("bind_"):
                        ref.check(case, "binding performs no arithmetic or moment admission",
                            attempt["categories"]["moment_boxes"] == attempt["categories"]["inverse_entries"] == 0
                            and all(v == 0 for g in attempt["arithmetic_work"].values() for v in g.values()))
            else:
                ref.check(case, "declared rejection category", attempt["status"] == frozen["negative_statuses"][case])
                ref.check(case, "no returned root or partial policy", record["result"] is None and record["failure"] is not None
                    and all(record["failure"][k] is None for k in ("root", "policy", "gap")))
                if record["failure"] is not None and "failure_record" in record["failure"]:
                    ref.check(case, "actual MomentFailure fields contain no partial result",
                        all(record["failure"]["failure_record"][k] is None for k in ("root", "policy", "gap")))
                ref.check(case, "rejection before arithmetic", all(v == 0 for g in attempt["arithmetic_work"].values() for v in g.values()))
        ref.backup_cases(records)
        for case, spec in frozen["trees"].items():
            if case != "P15":
                ref.tree_case(case, spec, frozen["expected_policies"][case], records[(case, "residual")])
        first, second = (records[("P15", f"bind_{i}")]["result"] for i in range(2))
        ref.check("P15", "whole critic identity changes", first is not None and second is not None and first["critic_sha256"] != second["critic_sha256"])
        if first is not None and second is not None:
            ref.check("P15", "every action context changes", all(a != b for ra, rb in zip(first["context_sha256"], second["context_sha256"]) for a, b in zip(ra, rb)))
            ref.check("P15", "metadata is not value or moment validation", all(r["value"] is None and r["moment_or_fee_validation_performed"] is False for r in (first, second)))
        late, persistent = (records[("N16", key)]["attempt"] for key in ("late_deadline", "persistent_deadline"))
        ref.check("N16", "late expiry after one computed leaf", late["categories"]["completed_nodes"] == 1 and late["phase"] == "residual_recursion" and late["deadline_expired"])
        ref.check("N16", "same deadline expires before new work", persistent["attempted_units"] == 0 and persistent["phase"] == "input_validation" and persistent["deadline_expired"])
        ref.check("N07", "quadratic feasibility branch rejected", "feasible moment set" in records[("N07", "reject_backup")]["attempt"]["original_error"]["message"])
        names = [f"P{i:02d}" for i in range(1, 17)] + [f"N{i:02d}" for i in range(1, 17)]
        cases = {case: all(x["passed"] for x in ref.checks if x["case"] == case) for case in names}
        return {"schema": "hepta.momentbox.independent-reference.v1", "case_results": cases,
            "cases_passed": sum(cases.values()), "case_count": 32,
            "checks_passed": sum(x["passed"] for x in ref.checks), "checks_total": len(ref.checks),
            "passed": all(x["passed"] for x in ref.checks), "checks": ref.checks,
            "reference_work": {"precision_decimal_digits": 100, "inverse_calls": ref.inverse_calls,
                "bisection_steps": ref.bisection_steps, "h_evaluations": ref.h_evaluations,
                "fixed_bisection_steps_per_nonzero_inverse": 280},
            "comparison_tolerance": str(TOLERANCE), "maximum_directed_slack": str(ENCLOSURE_SLACK),
            "elapsed_host_seconds": time.monotonic() - start,
            "candidate_seal_sha256": hashlib.sha256((root / "CANDIDATE_SEAL.json").read_bytes()).hexdigest(),
            "reference_scope": "independent numerical cross-check; not an outward-arithmetic proof or natural-data calibration",
            "authority": "DENY_ALL", "actual_host_fee": None, "natural_population_coverage": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = execute(args.candidate)
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 1048576:
        raise RuntimeError("reference output cap exceeded")
    with args.out.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({k: result[k] for k in ("passed", "cases_passed", "checks_passed", "checks_total", "reference_work", "elapsed_host_seconds")}, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
