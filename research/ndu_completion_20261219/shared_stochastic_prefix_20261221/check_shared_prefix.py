"""Exact saved Fraction checks of conditional-prefix gradients; no model calls."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import sys
import time
import traceback

import exact_models as m

HERE = Path(__file__).resolve().parent
SOURCES = ("THEORY_ZH.md", "BACKEND_CONTRACT_ZH.md", "exact_models.py",
           "check_shared_prefix.py", "PROTOCOL.md")


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    if isinstance(value, Q):
        return str(value)
    raise TypeError(type(value).__name__)


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=encode)


class Sink:
    def __init__(self, cases, atoms, checks):
        self.case_file, self.atom_file, self.check_file = cases, atoms, checks
        self.groups, self.atoms, self.checks = Counter(), Counter(), 0

    def atom(self, family, case_id, value):
        self.atoms[family] += 1
        self.atom_file.write(dump({"family": family, "case_id": case_id, **value})+"\n")

    def equal(self, label, actual, expected):
        self.checks += 1
        ok = actual == expected
        self.check_file.write(dump({"check": self.checks, "label": label,
                                   "actual": actual, "expected": expected, "passed": ok})+"\n")
        if not ok:
            for f in (self.case_file, self.atom_file, self.check_file):
                f.flush()
            raise AssertionError(label)

    def case(self, family, value):
        self.groups[family] += 1
        self.case_file.write(dump({"family": family, **value})+"\n")
        for f in (self.case_file, self.atom_file, self.check_file):
            f.flush()


def shared_cases(sink):
    family = "single_shared"
    for theta, phi, fee, n in product(m.GRID, m.GRID, m.FEES, m.REPLICAS):
        cid = f"{family}:{sink.groups[family]}"
        items = {key: [] for key in ("split", "loo", "naive", "joint_law")}
        mass, value = Q(0), Q(0)
        b0 = theta+phi+fee
        for z, ds, p, s0, scores in m.atoms(theta, phi, n):
            outputs = [m.single(theta, phi, fee, z, d) for d in ds]
            fs, aa = [x[0] for x in outputs], [x[1] for x in outputs]
            fbar, abar = sum(fs, Q(0))/n, m.scale(Q(1, n), m.add(*aa))
            bs = [(sum(fs, Q(0))-f)/(n-1) for f in fs]
            g = m.add(abar, m.scale(fbar-b0, s0),
                      m.scale(Q(1, n), m.add(*(m.scale(f, s) for f, s in zip(fs, scores)))))
            loo = m.add(abar, m.scale(fbar-b0, s0),
                        m.scale(Q(1, n), m.add(*(m.scale(f-b, s) for f, b, s in zip(fs, bs, scores)))))
            naive = m.add(abar, m.scale(Q(1, n), m.add(*(
                m.scale(f-b, m.add(s0, s)) for f, b, s in zip(fs, bs, scores)))))
            full = m.add(abar, m.scale(fbar, m.add(s0, *scores)))
            sink.atom(family, cid, {"z": z, "d": ds, "p": p, "F": fs, "A": aa,
                                   "S0": s0, "S": scores, "split": g, "loo": loo,
                                   "naive": naive, "joint_law": full})
            sink.equal(cid+":positive_atom", p > 0, True)
            sink.equal(cid+":prefix_cancellation", sum((f-b for f, b in zip(fs, bs)), Q(0)), Q(0))
            for key, v in (("split", g), ("loo", loo), ("naive", naive), ("joint_law", full)):
                items[key].append((p, v))
            mass += p
            value += p*fbar
        ref, grad, missing = m.closed_single(theta, phi, fee)
        between, within, centered, penalty = m.conditional_moments(theta, phi, fee, b0)
        means = {key: m.mean(rows) for key, rows in items.items()}
        v0, vl = m.variance(items["split"]), m.variance(items["loo"])
        sink.equal(cid+":mass", mass, Q(1))
        sink.equal(cid+":value", value, ref)
        for key in ("split", "loo", "joint_law"):
            sink.equal(cid+":"+key, means[key], grad)
        sink.equal(cid+":naive_bias", means["naive"], m.add(grad, m.scale(-1, missing)))
        sink.equal(cid+":zero_variance", v0, between+within/n)
        sink.equal(cid+":loo_variance", vl, between+centered/n+penalty/(n*(n-1)))
        sink.equal(cid+":nonnegative_variance_terms", min(between, within, centered, penalty) >= 0, True)
        sink.case(family, {"case_id": cid, "theta": theta, "phi": phi, "fee": fee,
                           "n": n, "value": value, "closed_gradient": grad, "means": means,
                           "missing_prefix": missing, "variance_split": v0, "variance_loo": vl,
                           "between": between, "within": within, "centered": centered,
                           "loo_penalty": penalty})


def joint_cases(sink):
    family = "joint"
    for theta, phi, fee in product(m.GRID, m.GRID, m.FEES):
        cid = f"{family}:{sink.groups[family]}"
        mass, value, raw, corrected = Q(0), Q(0), [], []
        for z, ds, p, s0, scores in m.atoms(theta, phi, 2):
            f, a, cost = m.joint(theta, phi, fee, z, ds)
            b0, bs = theta+phi+fee, [theta+z+ds[1], theta+z+ds[0]]
            g = m.add(a, m.scale(f, m.add(s0, *scores)))
            gb = m.add(a, m.scale(f-b0, s0), *(m.scale(f-b, s) for b, s in zip(bs, scores)))
            sink.atom(family, cid, {"z": z, "d": ds, "p": p, "F_joint": f,
                                   "cost": cost, "A": a, "S0": s0, "S": scores,
                                   "gradient": g, "baseline_gradient": gb})
            mass += p
            value += p*f
            raw.append((p, g))
            corrected.append((p, gb))
        ref, grad = m.closed_joint(theta, phi, fee)
        sink.equal(cid+":mass", mass, Q(1))
        sink.equal(cid+":value", value, ref)
        sink.equal(cid+":gradient", m.mean(raw), grad)
        sink.equal(cid+":conditional_baselines", m.mean(corrected), grad)
        single_value, single_grad, _ = m.closed_single(theta, phi, fee)
        sink.case(family, {"case_id": cid, "theta": theta, "phi": phi, "fee": fee,
                           "value": value, "gradient": grad, "wrong_single_value": single_value,
                           "wrong_single_gradient": single_grad})


def scalar_counters(sink):
    for family in ("prefix_counter", "correlated_counter"):
        for theta, n in product(m.COUNTER_GRID, m.REPLICAS):
            cid = f"{family}:{sink.groups[family]}"
            eg, eg2, naive = Q(0), Q(0), Q(0)
            for bit in (0, 1):
                p, s = m.bern(theta, bit), m.bern_score(theta, bit)
                fs = [Q(bit)]*n
                bs = [(sum(fs, Q(0))-f)/(n-1) for f in fs]
                ng = sum(((f-b)*s for f, b in zip(fs, bs)), Q(0))/n
                g = bit*s
                sink.atom(family, cid, {"shared_bit": bit, "replicas": n, "p": p,
                                       "correct_gradient": g, "naive_loo": ng})
                eg += p*g
                eg2 += p*g*g
                naive += p*ng
            sink.equal(cid+":true_gradient", eg, Q(1))
            sink.equal(cid+":naive_gradient", naive, Q(0))
            sink.equal(cid+":variance", eg2-eg*eg, (1-theta)/theta)
            sink.case(family, {"case_id": cid, "theta": theta, "n": n, "gradient": eg,
                               "naive_gradient": naive, "variance": eg2-eg*eg})
    family = "target_counter"
    for theta, n, mode in product(m.COUNTER_GRID, (2, 3), ("best", "complement")):
        cid = f"{family}:{sink.groups[family]}"
        mass, value, gradient, avg, avg_gradient = (Q(0),)*5
        for ds in product((0, 1), repeat=n):
            p, s = Q(1), Q(0)
            for d in ds:
                p *= m.bern(theta, d)
                s += m.bern_score(theta, d)
            f = Q(max(ds) if mode == "best" else min(ds))
            fbar = Q(sum(ds), n)
            sink.atom(family, cid, {"d": ds, "p": p, "joint_reward": f, "mean_reward": fbar,
                                   "score": s, "joint_gradient": f*s, "mean_gradient": fbar*s})
            mass += p
            value += p*f
            gradient += p*f*s
            avg += p*fbar
            avg_gradient += p*fbar*s
        vref = 1-(1-theta)**n if mode == "best" else theta**n
        gref = n*(1-theta)**(n-1) if mode == "best" else n*theta**(n-1)
        for name, got, want in (("mass", mass, Q(1)), ("joint_value", value, vref),
                                ("joint_gradient", gradient, gref), ("mean_value", avg, theta),
                                ("mean_gradient", avg_gradient, Q(1))):
            sink.equal(cid+":"+name, got, want)
        sink.case(family, {"case_id": cid, "theta": theta, "n": n, "mode": mode,
                           "joint_value": value, "joint_gradient": gradient,
                           "mean_value": avg, "mean_gradient": avg_gradient})
    family = "cost_counter"
    for theta, n in product(m.COUNTER_GRID, (2, 3)):
        cid = f"{family}:{sink.groups[family]}"
        fee, value, wrong, gradient, wrong_gradient = Q(1, 4), Q(0), Q(0), Q(0), Q(0)
        for z in (0, 1):
            p, s = m.bern(theta, z), m.bern_score(theta, z)
            f, fw = z-fee*(1+z), z-fee*(1+z)/n
            sink.atom(family, cid, {"z": z, "p": p, "request_return": f,
                                   "wrong_amortized_return": fw, "score": s})
            value += p*f
            wrong += p*fw
            gradient += p*f*s
            wrong_gradient += p*fw*s
        for name, got, want in (("value", value, theta-fee*(1+theta)),
                                ("wrong_value", wrong, theta-fee*(1+theta)/n),
                                ("gradient", gradient, 1-fee), ("wrong_gradient", wrong_gradient, 1-fee/n)):
            sink.equal(cid+":"+name, got, want)
        sink.case(family, {"case_id": cid, "theta": theta, "n": n, "fee": fee, "value": value,
                           "wrong_value": wrong, "gradient": gradient, "wrong_gradient": wrong_gradient})
    family, cid = "budget_counter", "budget_counter:0"
    prefix, branches, budget = 2, [3, 3], 5
    row = {"case_id": cid, "budget": budget, "prefix": prefix, "branches": branches,
           "each_request": [prefix+c for c in branches], "joint_deployment": prefix+sum(branches),
           "training_forward": prefix+sum(branches)}
    sink.atom(family, cid, row)
    sink.equal(cid+":each_request_fits", all(c <= budget for c in row["each_request"]), True)
    sink.equal(cid+":joint_request_fails", row["joint_deployment"] > budget, True)
    sink.case(family, row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.publication):
        raise ValueError("publication must identify the pre-published fixed source")
    if Path(m.__file__).resolve() != HERE/"exact_models.py":
        raise ValueError("imported finite model has a different source path")
    before = {name: identity(HERE/name) for name in SOURCES}
    freeze_path = HERE/"SOURCE_FREEZE.json"
    freeze_before = identity(freeze_path)
    freeze = json.loads(freeze_path.read_text())
    if freeze["sources"] != before or freeze["plan"] != m.PLAN:
        raise ValueError("source/plan differs from frozen candidate")
    out = args.output.resolve()
    if out == HERE or HERE in out.parents:
        raise ValueError("output must be outside the frozen source directory")
    out.mkdir()
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    passed, failure, sink = False, None, None
    try:
        with (out/"cases.jsonl").open("x") as c, (out/"atoms.jsonl").open("x") as a, (out/"checks.jsonl").open("x") as k:
            sink = Sink(c, a, k)
            shared_cases(sink)
            joint_cases(sink)
            scalar_counters(sink)
            for family in sink.groups:
                sink.equal(family+":case_count", sink.groups[family], m.PLAN[family+"_cases"])
                sink.equal(family+":atom_count", sink.atoms[family], m.PLAN[family+"_atoms"])
            sink.equal("total_cases", sum(sink.groups.values()), m.PLAN["cases"])
            sink.equal("total_atoms", sum(sink.atoms.values()), m.PLAN["atoms"])
            sink.equal("total_checks", sink.checks+1, m.PLAN["checks"])
        passed = True
    except BaseException:
        failure = traceback.format_exc()
    after = {name: identity(HERE/name) for name in SOURCES}
    freeze_after = identity(freeze_path)
    passed = passed and before == after and freeze_before == freeze_after
    result = {"passed": passed, "exit_code": 0 if passed else 1, "publication": args.publication,
              "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
              "elapsed_seconds": time.perf_counter()-clock, "python": sys.version,
              "plan": m.PLAN, "sources_before": before, "sources_after": after,
              "freeze_before": freeze_before, "freeze_after": freeze_after,
              "cases": dict(sink.groups) if sink else {}, "atoms": dict(sink.atoms) if sink else {},
              "checks": sink.checks if sink else 0, "failure": failure}
    (out/"RESULT.json").write_text(dump(result)+"\n")
    manifest = {p.name: identity(p) for p in sorted(out.iterdir()) if p.is_file()}
    (out/"MANIFEST.json").write_text(dump(manifest)+"\n")
    print(dump({"passed": passed, "cases": sum(result["cases"].values()),
                "atoms": sum(result["atoms"].values()), "checks": result["checks"]}))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
