#!/usr/bin/env python3
"""Saved-data arithmetic only. Imports no candidate, fixture, model, or provider module."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

N = 3
FILES = ("QUALIFICATION.json", "CASES.jsonl", "ATOMS.jsonl", "CHECKS.jsonl",
         "NEGATIVES.jsonl", "INPUT_OBJECTIVES.json", "WORK.json", "SOURCE_IDENTITY.json")
MENU_SHA = "45f5468f589d2f94252852844ef02201298a3505cc47725a96fb796c69fa7017"


def J(record):
    v = F(record["v"])
    g = tuple(F(a) for a in record["g"])
    h = tuple(tuple(F(a) for a in row) for row in record["h"])
    if len(g) != N or len(h) != N or any(len(row) != N for row in h):
        raise ValueError("saved jet dimensions")
    return v, g, h


def constant(v):
    z = (F(0),) * N
    return F(v), z, (z,) * N


def add(a, b):
    return (a[0] + b[0], tuple(a[1][i] + b[1][i] for i in range(N)),
            tuple(tuple(a[2][i][j] + b[2][i][j] for j in range(N)) for i in range(N)))


def scale(a, c):
    c = F(c)
    return (a[0] * c, tuple(v * c for v in a[1]),
            tuple(tuple(v * c for v in row) for row in a[2]))


def multiply(a, b):
    return (a[0] * b[0],
            tuple(a[1][i] * b[0] + a[0] * b[1][i] for i in range(N)),
            tuple(tuple(a[2][i][j] * b[0] + a[0] * b[2][i][j]
                         + a[1][i] * b[1][j] + a[1][j] * b[1][i]
                         for j in range(N)) for i in range(N)))


def total(items):
    value = constant(0)
    for item in items:
        value = add(value, item)
    return value


def symbolic(mean, variance, cost):
    beta, delta = F(1, 8), F(1)
    D = 1 + variance[0]
    value = (mean[0] - cost[0] + beta, -beta)
    g = tuple((mean[1][i] - cost[1][i], -beta * variance[1][i] / (2 * D))
              for i in range(N))
    h = tuple(tuple((mean[2][i][j] - cost[2][i][j],
                     -beta * variance[2][i][j] / (2 * D)
                     + beta * variance[1][i] * variance[1][j] / (4 * D**2))
                    for j in range(N)) for i in range(N))
    return D, value, g, h


def saved_symbolic(record):
    return (F(record["positive_radical_squared"]),
            tuple(F(a) for a in record["value"]),
            tuple(tuple(F(a) for a in row) for row in record["g"]),
            tuple(tuple(tuple(F(a) for a in pair) for pair in row) for row in record["h"]))


def pair_nonzero(pair, D):
    a, b = pair
    if b == 0:
        return a != 0
    return not (a * b < 0 and a * a == b * b * D)


def serial(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, (tuple, list)):
        return [serial(v) for v in x]
    if isinstance(x, dict):
        return {k: serial(v) for k, v in x.items()}
    return x


class Audit:
    def __init__(self, path):
        self.handle = path.open("xb")
        self.count = self.failures = self.bytes = 0

    def eq(self, label, actual, expected):
        passed = actual == expected
        data = (json.dumps(serial({"id": label, "pass": passed, "actual": actual,
                                    "expected": expected}), sort_keys=True,
                           separators=(",", ":")) + "\n").encode("ascii")
        if self.bytes + len(data) > 4 * 1024 * 1024:
            raise ValueError("saved auditor artifact cap")
        self.handle.write(data)
        self.bytes += len(data)
        self.count += 1
        self.failures += not passed

    def close(self):
        self.handle.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--source-pins", required=True)
    parser.add_argument("--source-pins-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source = Path(args.input).resolve()
    output = Path(args.output).resolve()
    if source == output or source in output.parents:
        raise ValueError("audit output must be outside saved input")
    pins_raw = Path(args.source_pins).read_bytes()
    if hashlib.sha256(pins_raw).hexdigest() != args.source_pins_sha256:
        raise ValueError("external source-pins identity mismatch")
    pins = json.loads(pins_raw)
    artifacts, records = [], {}
    for name in FILES:
        path = source / name
        if path.is_symlink() or path.stat().st_size > 4194304:
            raise ValueError("saved artifact domain")
        raw = path.read_bytes()
        artifacts.append({"path": name, "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()})
        records[name] = ([json.loads(row) for row in raw.splitlines()]
                         if name.endswith(".jsonl") else json.loads(raw))
    output.mkdir(parents=False, exist_ok=False)
    check = Audit(output / "AUDIT_CHECKS.jsonl")
    cases = {row["case_id"]: row for row in records["CASES.jsonl"]}
    atoms_by_case = {name: [] for name in cases}
    for atom in records["ATOMS.jsonl"]:
        atoms_by_case[atom["case_id"]].append(atom)
    check.eq("counts", (len(cases), len(records["ATOMS.jsonl"]),
                       len(records["CHECKS.jsonl"]), len(records["NEGATIVES.jsonl"])),
             (8, 284, 17090, 16))
    identifiers = [row["id"] for row in records["CHECKS.jsonl"]]
    check.eq("unique_original_checks", len(set(identifiers)), 17090)
    for index, row in enumerate(records["CHECKS.jsonl"]):
        check.eq("original_check:" + str(index),
                 row["pass"] is True and row["actual"] == row["expected"], True)
    identity = records["SOURCE_IDENTITY.json"]
    check.eq("menu_identity", identity["menu_sha256"], MENU_SHA)
    check.eq("source_pins_identity", identity["source_pins_sha256"], args.source_pins_sha256)
    expected = {r["path"]: (r["bytes"], r["sha256"]) for r in pins["files"]}
    for side in ("before", "after"):
        observed = {r["path"]: (r["bytes"], r["sha256"]) for r in identity[side]}
        check.eq("source:" + side, observed, expected)
        check.eq("source_matches:" + side,
                 all(r["matches_expected"] is True for r in identity[side]), True)
    check.eq("source_unchanged", identity["before"], identity["after"])
    derived = {}
    for name, case in cases.items():
        atoms = atoms_by_case[name]
        gate = tuple(J(a) for a in case["law_gate"])
        conditional = tuple(tuple(tuple(J(a) for a in row) for row in branch)
                            for branch in case["law_conditional"])
        K, M = len(gate), len(conditional[0])
        for k, row in enumerate((gate,) + tuple(r for branch in conditional for r in branch)):
            check.eq(name + ":factor:" + str(k), total(row), constant(1))
            check.eq(name + ":factor_positive:" + str(k), all(a[0] > 0 for a in row), True)
            check.eq(name + ":factor_symmetric:" + str(k),
                     all(a[2][i][j] == a[2][j][i] for a in row
                         for i in range(N) for j in range(N)), True)
        for index, atom in enumerate(atoms):
            tag = name + ":atom:" + str(index)
            y, q = atom["y"], J(atom["q"])
            components = []
            component_scores, component_log_hessians = [], []
            for h in range(K):
                factors = (gate[h],) + tuple(conditional[h][m][y[m]] for m in range(M))
                component = constant(1)
                s, t = [F(0)] * N, [[F(0)] * N for _ in range(N)]
                for factor in factors:
                    component = multiply(component, factor)
                    for i in range(N):
                        s[i] += factor[1][i] / factor[0]
                        for j in range(N):
                            t[i][j] += (factor[2][i][j] / factor[0]
                                        - factor[1][i] * factor[1][j] / factor[0]**2)
                components.append(component)
                component_scores.append(s)
                component_log_hessians.append(t)
                check.eq(tag + ":component:" + str(h), component, J(atom["components"][h]))
            check.eq(tag + ":joint", q, total(components))
            check.eq(tag + ":component_scores", tuple(tuple(v) for v in component_scores),
                     tuple(tuple(F(v) for v in row) for row in atom["component_s"]))
            check.eq(tag + ":component_log_hessians",
                     tuple(tuple(tuple(r) for r in v) for v in component_log_hessians),
                     tuple(tuple(tuple(F(v) for v in r) for r in h)
                           for h in atom["component_t"]))
            posterior = [a[0] / q[0] for a in components]
            s = [sum(posterior[h] * component_scores[h][i] for h in range(K))
                 for i in range(N)]
            t = [[sum(posterior[h] * (component_log_hessians[h][i][j]
                       + (component_scores[h][i] - s[i]) * (component_scores[h][j] - s[j]))
                       for h in range(K)) for j in range(N)] for i in range(N)]
            check.eq(tag + ":score", tuple(s), tuple(F(v) for v in atom["s"]))
            check.eq(tag + ":log_hessian", tuple(tuple(row) for row in t),
                     tuple(tuple(F(v) for v in row) for row in atom["t"]))
            mean_t = tuple(tuple(sum(posterior[h] * component_log_hessians[h][i][j]
                                    for h in range(K)) for j in range(N)) for i in range(N))
            covariance_t = tuple(tuple(t[i][j] - mean_t[i][j] for j in range(N))
                                 for i in range(N))
            density_second = tuple(tuple(t[i][j] + s[i] * s[j] for j in range(N))
                                   for i in range(N))
            for field, actual in (("mean_component_t", mean_t),
                                  ("posterior_score_covariance", covariance_t),
                                  ("density_second", density_second)):
                check.eq(tag + ":" + field, actual,
                         tuple(tuple(F(v) for v in row) for row in atom[field]))
            for h in range(K):
                post = J(atom["posterior"][h])
                pg = tuple(posterior[h] * (component_scores[h][i] - s[i]) for i in range(N))
                ph = tuple(tuple(posterior[h] * (component_log_hessians[h][i][j] - t[i][j]
                           + (component_scores[h][i] - s[i]) * (component_scores[h][j] - s[j]))
                           for j in range(N)) for i in range(N))
                check.eq(tag + ":posterior:" + str(h), post, (posterior[h], pg, ph))
        check.eq(name + ":normalization", total(J(a["q"]) for a in atoms), constant(1))
        mean = total(multiply(J(a["q"]), J(a["payoff"])) for a in atoms)
        second = total(multiply(J(a["q"]), multiply(J(a["payoff"]), J(a["payoff"])))
                       for a in atoms)
        variance = add(second, scale(multiply(mean, mean), -1))
        check.eq(name + ":mean", mean, J(case["mean"]))
        check.eq(name + ":second", second, J(case["second_moment"]))
        check.eq(name + ":variance", variance, J(case["variance"]))
        check.eq(name + ":NDU", symbolic(mean, variance, J(case["cost"])),
                 saved_symbolic(case["ndu"]))
        qualities = tuple(tuple(J(a) for a in row) for row in case["qualities"])
        qmean = tuple(total(multiply(J(a["q"]), qualities[m][a["y"][m]]) for a in atoms)
                      for m in range(M))
        for m in range(M):
            check.eq(name + ":quality_mean:" + str(m), qmean[m],
                     J(case["factorized_moments"]["mean"][m]))
            for k in range(M):
                covariance = total(multiply(J(a["q"]), multiply(
                    add(qualities[m][a["y"][m]], scale(qmean[m], -1)),
                    add(qualities[k][a["y"][k]], scale(qmean[k], -1)))) for a in atoms)
                check.eq(name + ":covariance:" + str(m) + "," + str(k), covariance,
                         J(case["factorized_moments"]["covariance"][m][k]))
        derived[name] = (mean, second, variance)
    for row in records["NEGATIVES.jsonl"]:
        check.eq("negative_receipt:" + row["negative_id"], row["detected"], True)
        if row["negative_id"].startswith(("N06_", "N07_", "N08_")):
            w = row["witness"]
            D = F(w["radical_squared"])
            difference = tuple(tuple(F(a) for a in pair) for pair in w["true_minus_cut_gradient"])
            check.eq("negative_exact_nonzero:" + row["negative_id"],
                     any(pair_nonzero(pair, D) for pair in difference), True)
    objective = records["INPUT_OBJECTIVES.json"]
    check.eq("two_input_contracts", (objective["primary_contract"], objective["diagnostic_contract"]),
             ("fixed_input_mean_of_conditional_NDU", "single_NDU_over_mixed_input_output_law"))
    terms = objective["conditional_terms"]
    means = total(scale(derived[t["case_id"]][0], F(t["input_weight"])) for t in terms)
    seconds = total(scale(derived[t["case_id"]][1], F(t["input_weight"])) for t in terms)
    costs = total(scale(J(cases[t["case_id"]]["cost"]), F(t["input_weight"])) for t in terms)
    variance = add(seconds, scale(multiply(means, means), -1))
    check.eq("mixed_mean", means, J(objective["mixed_mean"]))
    check.eq("mixed_variance", variance, J(objective["mixed_variance"]))
    check.eq("mixed_ndu", symbolic(means, variance, costs), saved_symbolic(objective["mixed_ndu"]))
    check.eq("qualification_state", records["QUALIFICATION.json"]["state"], "PASS_FIXED_FINITE_ALGEBRA")
    check.close()
    report = {"schema": "hepta.shared_latent_joint.saved_audit.v1",
              "status": "PASS_SAVED_ARITHMETIC" if check.failures == 0 else "FAILED",
              "checks": check.count, "failures": check.failures, "artifacts": artifacts,
              "candidate_imports": 0, "candidate_replays": 0, "provider_calls": 0,
              "native_F_or_B": 0, "numerical_roots_or_matrix_inverses": 0,
              "independent_scope": "Saved factor/joint/posterior 2-jet, score, full moments/covariance, symbolic NDU and input mixing arithmetic.",
              "receipt_only_scope": [
                  "Normal execution/collection provenance must be joined externally.",
                  "Guard exceptions and H-contract rejections are original execution receipts.",
                  "Derivative-cut primal identity and construction remain original execution receipts.",
                  "Other negative witness generation is not rerun; original scalar-check arithmetic is recounted.",
                  "Elapsed time and native/provider zero counters are receipts, not independently observed here."],
              "empirical_or_native_joint_model_claim": False}
    target = output / "AUDIT_REPORT.json"
    with target.open("x") as handle:
        json.dump(report, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps(report, sort_keys=True))
    return 0 if check.failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
