"""Static numerical-path comparison and fixed rational algebra, never a fit."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import resource
import time
from fractions import Fraction

import guard_curvature

ROOT = Path(__file__).resolve().parent
ORIGINAL_SHA = "87adfff158db5366b2e2fc959339b749ae9d3d9beb82fff3ed47b0bdea5d3325"


def dump(node):
    return ast.dump(node, include_attributes=False)


def function(text, name):
    return next(node for node in ast.parse(text).body if isinstance(node, ast.FunctionDef) and node.name == name)


def numerical_path_check():
    original_text = (ROOT.parent / "t7/rules.py").read_text()
    if hashlib.sha256(original_text.encode()).hexdigest() != ORIGINAL_SHA:
        raise AssertionError("Original T7 fit identity differs")
    new_text = (ROOT / "rules.py").read_text()
    original = function(original_text, "fit")
    candidate = copy.deepcopy(function(new_text, "guarded_fit"))
    if [arg.arg for arg in candidate.args.args] != [arg.arg for arg in original.args.args] + ["guard_state", "proof_budget"]:
        raise AssertionError("Guarded signature changed original arguments")
    candidate.name = "fit"
    candidate.args.args = candidate.args.args[:-2]
    removed_setup = removed_branch = changed_labels = removed_result_keys = 0
    body = []
    for node in candidate.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "guard"):
            expected = ast.parse("guard = GuardSession(seed, data, protocol, guard_state, proof_budget)").body[0]
            if dump(node) != dump(expected):
                raise AssertionError("Guard setup differs from disclosed insertion")
            removed_setup += 1
            continue
        if isinstance(node, ast.For):
            expected = ast.parse('guard_decision = guard.check(index, raw, current_bound, step)\nif guard_decision["stop"]:\n    stop_reason = "armijo_a_global_remainder_below_floor"\n    break').body
            if [dump(x) for x in node.body[:2]] != [dump(x) for x in expected]:
                raise AssertionError("Guard does not precede the untouched diagnostics block")
            node.body = node.body[2:]
            removed_branch += 1
        body.append(node)
    candidate.body = body
    for node in ast.walk(candidate):
        if isinstance(node, ast.Dict):
            kept_keys, kept_values = [], []
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value in ("guard", "algorithm_rule"):
                    expected = ast.parse("guard.summary()" if key.value == "guard" else "arm", mode="eval").body
                    if dump(value) != dump(expected):
                        raise AssertionError("Unexpected extra result semantics")
                    removed_result_keys += 1
                    continue
                if isinstance(key, ast.Constant) and key.value == "arm":
                    if not isinstance(value, ast.Name) or value.id != "GUARDED_ARM":
                        raise AssertionError("New report label must be explicit")
                    value = ast.Name(id="arm", ctx=ast.Load())
                    changed_labels += 1
                kept_keys.append(key)
                kept_values.append(value)
            node.keys, node.values = kept_keys, kept_values
    if (removed_setup, removed_branch, changed_labels, removed_result_keys) != (1, 1, 2, 2):
        raise AssertionError("Unexpected disclosed insertion counts")
    if dump(candidate) != dump(original):
        raise AssertionError("Original numerical AST changed beyond disclosed guard/report insertions")
    module = ast.parse(new_text)
    aliases = {node.targets[0].id: node.value for node in module.body
               if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}
    for name in ("diagnostics", "score", "S", "acceptance_bounds", "training_bounds", "subtract", "summarize"):
        expected = ast.parse("frozen_rules." + name, mode="eval").body
        if name not in aliases or dump(aliases[name]) != dump(expected):
            raise AssertionError("Frozen numerical function alias differs")
    expected_dispatch = '''def run_fit(domain, seed, arm, data, protocol, native, curves, guard_state, proof_budget):
    if arm in ("monotone_backtracking", "fixed_monotone_gate"):
        return frozen_rules.fit(domain, seed, arm, data, protocol, native, curves)
    if arm == GUARDED_ARM:
        return guarded_fit(domain, seed, "monotone_backtracking", data, protocol,
                           native, curves, guard_state, proof_budget)
    raise ValueError("Unexpected predeclared T8 arm")
'''
    if dump(function(new_text, "run_fit")) != dump(function(expected_dispatch, "run_fit")):
        raise AssertionError("Original baseline/fixed dispatch or algorithm/report split changed")
    return {"original_T7_rules_sha256": ORIGINAL_SHA,
            "numerical_fit_ast_equal_after_disclosed_insertions": True,
            "removed_guard_setups": removed_setup, "removed_guard_branches": removed_branch,
            "changed_report_labels": changed_labels, "removed_result_metadata_keys": removed_result_keys,
            "baseline_and_fixed_direct_original_dispatch": True, "guard_algorithm_arm_is_original": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    source_files = sorted(path for path in ROOT.iterdir() if path.suffix in (".py", ".json", ".md", ".in")
                          and path.name not in ("SOURCE_LOCK.json", "PREFLIGHT_CHECKS.json", "CLOUD_BUNDLE.json")
                          and not path.name.startswith("cloud_entry_"))
    syntax = []
    for path in source_files:
        if path.suffix == ".py" or path.name == "cloud_template.py.in":
            ast.parse(path.read_text())
            syntax.append(path.name)
    path_check = numerical_path_check()
    fixed = guard_curvature.fixed_checks()
    # Repeated weights are checked against an exact rational, not the global Decimal context.
    a = guard_curvature.IntervalArithmetic()
    mean = a.downward_mean([guard_curvature.Decimal(1), guard_curvature.Decimal(2), guard_curvature.Decimal(2)])
    if Fraction(mean) > Fraction(5, 3):
        raise AssertionError("Directed duplicate-weight mean exceeds the exact mean")
    result = {"schema": "hepta.cell.T8.preexecution-checks.v1", "status": "passed",
              "numerical_path": path_check, "fixed_rational_algebra": fixed,
              "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files},
              "syntax_checked_files": syntax,
              "cost_before_result_write": {"cpu_seconds": time.process_time() - start_cpu,
                                            "wall_seconds": time.perf_counter() - start_wall},
              "budget": {"cpu_seconds": 30, "outer_wall_seconds": 60},
              "new_study_worlds": 0, "rng_calls": 0, "fit_calls": 0, "native_calls": 0}
    with args.output.open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"status": result["status"], "source_count": len(source_files),
                      "syntax_count": len(syntax), "fixed_AD_cases": len(fixed["ad_cases"]),
                      "strict_floor_cases": len(fixed["strict_floor_cases"]),
                      "numerical_path_passed": True, "new_study_worlds": 0, "native_calls": 0}))


if __name__ == "__main__":
    main()
