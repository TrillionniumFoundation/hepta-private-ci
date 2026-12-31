"""Frozen deterministic qualification, not a sample of real external task gain."""

import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
import time
import traceback

from .arbitrary_prior import ArbitraryPriorStoppingField as Field, LoadedArbitraryPriorHead as Head
from .arbitrary_reference import exhaustive_optimum, posterior, stop_value
from .arbitrary_solver import ConstructionBudgetExceeded, ConstructionLimits
from .field import StoppingField, canonical, pair


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(output, protocol_file):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    protocol_bytes = protocol_file.read_bytes()
    protocol = json.loads(protocol_bytes)
    source_root = Path(__file__).resolve().parent
    source_names = ("field.py", "arbitrary_solver.py", "arbitrary_prior.py",
                    "arbitrary_reference.py", "qualify_arbitrary_prior.py")
    sources = {name: dict(bytes=len((source_root/name).read_bytes()),
                         sha256=sha((source_root/name).read_bytes())) for name in source_names}
    for name in source_names:
        (output/name).write_bytes((source_root/name).read_bytes())
    (output/"PROTOCOL.json").write_bytes(protocol_bytes)
    result = dict(schema="hepta.arbitrary-prior-field-qualification.v1", status="running",
                  protocol_sha256=sha(protocol_bytes), sources=sources,
                  checks=[], artifacts=[], exhaustive_reference=[], counters={})
    checks = result["checks"]
    def check(name, condition):
        checks.append(dict(name=name, passed=bool(condition)))
        if not condition:
            raise AssertionError(name)
    def rejected(name, operation, kind=ValueError, limit=None):
        try:
            operation()
        except kind as error:
            check(name, limit is None or getattr(error, "limit", None) == limit)
        else:
            check(name, False)
    compiled, reloads, forwards, symbols, total_policies = 0, 0, 0, 0, 0
    try:
        accuracies = [F(*x) for x in protocol["accuracies"]]
        priors = [F(*x) for x in protocol["priors"]]
        costs = [F(*x) for x in protocol["costs"]]
        for case, (p, b, c) in enumerate(product(accuracies, priors, costs)):
            label = f"matrix-{case}"
            model = Field(b, p, c)
            compiled += 1
            payload = model.dumps()
            artifact_path = output/f"HEAD_{case:03d}.json"
            artifact_path.write_bytes(payload)
            head = Head(artifact_path.read_bytes())
            reloads += 1
            s = model.solution
            result["artifacts"].append(dict(file=artifact_path.name, bytes=len(payload),
                sha256=sha(payload), prior=pair(b), accuracy=pair(p), cost=pair(c),
                interior_states=len(s.interior), states=len(s.indices),
                policy_evaluations=s.policy_evaluations, rational_operations=s.rational_operations,
                largest_rational_bits=s.largest_rational_bits,
                initial_value=pair(s.values[s.initial_state]),
                initial_expected_steps=pair(s.expected_steps[s.initial_state])))
            check(label+"/source-input", (model.prior, model.accuracy, model.observation_cost) == (b, p, c))
            check(label+"/initial", s.indices[head.initial_state] == 0)
            check(label+"/passes", s.policy_evaluations <= len(s.interior) + 1)
            additions = [k for group in s.improvement_additions for k in group]
            check(label+"/strict-growth", all(s.improvement_additions)
                  and len(additions) == len(set(additions)))
            check(label+"/adoption", model.document()["production_adoption"] is False
                  and model.document()["native_profile_qualified"] is False)
            for row, index in enumerate(s.indices):
                q = posterior(b, p, index)
                check(f"{label}/posterior-{index}", q == s.beliefs[row])
                inference = head.forward(row)
                forwards += 1
                check(f"{label}/forward-{index}", inference["q"] == s.weights[row]
                      and inference["value"] == s.values[row] and inference["action"] == s.actions[row])
                check(f"{label}/cost-{index}", s.values[row] == s.success_probabilities[row] - c*s.expected_steps[row])
                if inference["action"] != 2:
                    check(f"{label}/terminal-{index}", s.values[row] == max(q, 1 - q)
                          and s.expected_steps[row] == 0 and s.children[row] is None)
                    rejected(f"{label}/terminal-observe-{index}", lambda r=row: head.observe(r, "positive"))
                else:
                    for symbol, delta in (("negative", -1), ("positive", 1)):
                        child = head.observe(row, symbol)
                        symbols += 1
                        check(f"{label}/child-{index}-{symbol}", s.indices[child] == index + delta)
            mirror = Field(1 - b, p, c).solution
            compiled += 1
            mirror_rows = {k: i for i, k in enumerate(mirror.indices)}
            for row, index in enumerate(s.indices):
                other = mirror_rows[-index]
                check(f"{label}/reflection-{index}", s.weights[row] == (
                    mirror.weights[other][1], mirror.weights[other][0], mirror.weights[other][2])
                    and s.expected_steps[row] == mirror.expected_steps[other])
        for case, (pp, bb, cc) in enumerate(product(protocol["exhaustive_accuracies"],
                                                   protocol["exhaustive_priors"],
                                                   protocol["exhaustive_costs"])):
            p, b, c = F(*pp), F(*bb), F(*cc)
            actual = Field(b, p, c).solution
            compiled += 1
            reference = exhaustive_optimum(b, p, c, protocol["exhaustive_state_limit"])
            total_policies += reference["enumerated_policies"]
            check(f"exhaustive-{case}/indices", actual.interior == reference["indices"])
            actual_rows = {k: i for i, k in enumerate(actual.indices)}
            for index, value, expected, observe in zip(reference["indices"], reference["values"],
                    reference["expected_steps"], reference["policy"]):
                row = actual_rows[index]
                check(f"exhaustive-{case}/value-{index}", actual.values[row] == value)
                check(f"exhaustive-{case}/steps-{index}", actual.expected_steps[row] == expected)
                check(f"exhaustive-{case}/action-{index}", (actual.actions[row] == 2) == observe)
            values = dict(zip(reference["indices"], reference["values"]))
            for index, row in actual_rows.items():
                q = posterior(b, p, index)
                a = q*p + (1 - q)*(1 - p)
                left = values.get(index - 1, stop_value(b, p, index - 1))
                right = values.get(index + 1, stop_value(b, p, index + 1))
                check(f"exhaustive-{case}/all-Q-{index}", actual.weights[row] ==
                      (q, 1 - q, -c + (1 - a)*left + a*right))
            result["exhaustive_reference"].append(dict(prior=bb, accuracy=pp, cost=cc,
                indices=list(reference["indices"]), values=[pair(x) for x in reference["values"]],
                expected_steps=[pair(x) for x in reference["expected_steps"]],
                observe=list(reference["policy"]), policies=reference["enumerated_policies"]))
        for p in accuracies:
            old = StoppingField(p, F(1, 64))
            for m in range(5):
                c = old.price(m)
                for cost in (c, c*F(999, 1000), c*F(1001, 1000)):
                    a, expected = Field(F(1, 2), p, cost).solution, StoppingField(p, cost)
                    compiled += 1
                    for row, k in enumerate(a.indices):
                        check(f"half-{p}-{m}-{cost}/Q-{k}", a.weights[row] == expected.action_values(k))
                        check(f"half-{p}-{m}-{cost}/time-{k}", a.expected_steps[row] == expected.expected_steps(k))
        baseline = Field(F(1, 3), F(3, 4), F(1, 64))
        check("fixed-half-reference", Field(F(1, 2), F(3, 4), F(1, 64)).solution.values[
              Field(F(1, 2), F(3, 4), F(1, 64)).solution.initial_state] == F(393, 448))
        for parameter, value in (("prior", F(2, 3)), ("accuracy", F(4, 5)), ("observation_cost", F(1, 32))):
            changed = replace(baseline, **{parameter: value})
            check("replace-"+parameter, changed.dumps() != baseline.dumps()
                  and changed.solution.prior == changed.prior and changed.solution.cost == changed.observation_cost)
        for bad in (True, 0.5, "1/2", F(-1, 2), F(3, 2)):
            rejected("bad-prior-"+repr(bad), lambda x=bad: Field(x, F(3, 4), F(1, 64)))
        for bad in (True, F(1, 2), F(1), F(1, 3), 0.75):
            rejected("bad-accuracy-"+repr(bad), lambda x=bad: Field(F(1, 2), x, F(1, 64)))
        for bad in (True, 0, -1, 0.25):
            rejected("bad-cost-"+repr(bad), lambda x=bad: Field(F(1, 2), F(3, 4), x))
        rejected("input-bits", lambda: Field(F(1, 1 << 65), F(3, 4), F(1, 64)))
        for name, number, parameters in (
            ("max_interior_states", 0, (F(1, 2), F(3, 4), F(1, 64))),
            ("max_abs_index", 0, (F(1, 3), F(3, 4), F(1, 64))),
            ("max_discovery_steps", 1, (F(1, 2), F(3, 4), F(1, 64))),
            ("max_policy_evaluations", 1, (F(1, 2), F(3, 4), F(1, 64))),
            ("max_operations", 1, (F(1, 2), F(3, 4), F(1, 64))),
            ("max_rational_bits", 64, (F(1, (1 << 63) - 1), F(3, 4), F(1, 64))),
        ):
            limits = replace(ConstructionLimits(), **{name: number})
            rejected("budget-"+name, lambda p=parameters, l=limits: Field(*p, l),
                     ConstructionBudgetExceeded, name)
        rejected("unbounded-near-half", lambda: Field(F(1, 2), F(257, 512), F(1, 64)),
                 ConstructionBudgetExceeded)
        payload = baseline.dumps()
        tamper = [
            ("initial", lambda d: d.update(initial_state=0)),
            ("prior", lambda d: d["task"].update(initial_belief=[2, 3])),
            ("q", lambda d: d["linear_head"]["weights"][0].__setitem__(2, [0, 1])),
            ("children", lambda d: d["children"].__setitem__(d["initial_state"], None)),
            ("steps", lambda d: d["expected_steps"].__setitem__(d["initial_state"], [0, 1])),
            ("unknown", lambda d: d.update(unrecognized=True)),
            ("native", lambda d: d.update(native_profile_qualified=True)),
            ("count", lambda d: d["construction"].update(policy_evaluations=0)),
        ]
        for name, mutate in tamper:
            document = json.loads(payload)
            mutate(document)
            rejected("tamper-"+name, lambda d=document: Head(canonical(d)))
        for name, bad in (("newline", payload+b"\n"), ("duplicate", b'{"x":1,"x":2}'),
                          ("float", b'{"x":0.5}'), ("depth", b"["*33+b"0"+b"]"*33),
                          ("nonfinite", b'{"x":NaN}'), ("utf8", b"\xff")):
            rejected("decode-"+name, lambda b=bad: Head(b))
        head = Head(payload)
        for state in (True, -1, len(head.weights), 1.0):
            rejected("bad-state-"+repr(state), lambda s=state: head.forward(s))
        for symbol in (True, 1, "Positive", ""):
            rejected("bad-symbol-"+repr(symbol), lambda s=symbol: head.observe(head.initial_state, s))
        for name in source_names:
            check("source-unchanged-"+name, sha((source_root/name).read_bytes()) == sources[name]["sha256"])
        result["status"] = "passed"
    except Exception as error:
        result["status"] = "failed"
        result["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    result["counters"] = dict(explicit_field_constructions=compiled, saved_head_reloads=reloads,
        saved_head_forwards=forwards, synthetic_symbol_steps=symbols, exhaustive_policies=total_policies,
        new_external_samples=0, gradient_steps=0, provider_calls=0, native_calls=0)
    result["passed_checks"] = sum(c["passed"] for c in checks)
    result["check_count"] = len(checks)
    result["elapsed_seconds_before_result_write"] = time.perf_counter() - started
    result["scope"] = "exact deterministic construction and independent exhaustive reference under supplied binary laws"
    result["production_adoption"] = False
    result["hia_qualified"] = False
    (output/"RESULT.json").write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "artifacts", "sources", "exhaustive_reference")}, ensure_ascii=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    args = parser.parse_args()
    sys.exit(run(args.output, args.protocol))
