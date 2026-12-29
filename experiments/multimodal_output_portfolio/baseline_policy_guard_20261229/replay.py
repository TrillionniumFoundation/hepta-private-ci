"""Seal guard choices before parsing retained stationary policy-value oracles."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time
import traceback

from .guard import conservative_improvement, rational


STAGE5_FREEZE = "497db097dd2d9dfce12fcaafebeb8a933a9ec025ec7726dcb4df017fe4342c95"
INPUT_SHA = "2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e"
ALLOWANCE = F(1, 10**65)
NAMES = ("INPUTS.json", "RUST_OUTPUT.tsv", "DECIMAL_ROOTS.json", "QUALIFICATION.json")


def identity(path):
    value = path.read_bytes()
    return dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())


def write(path, value):
    with path.open("x") as handle:
        handle.write(json.dumps(value, indent=2, allow_nan=False)+"\n")


def execute(args):
    started = time.perf_counter()
    source = Path(__file__).parent
    source_names = ("__init__.py", "guard.py", "qualify_guard.py", "replay.py", "THEORY_ZH.md", "PRE_RUN_PROTOCOL.md")
    sources = {name: identity(source/name) for name in source_names}
    manifest_identity = identity(args.input_manifest)
    manifest = json.loads(args.input_manifest.read_text())
    assert manifest["schema"] == "hepta.baseline-guard.stage5-inputs.v1"
    assert manifest["stage5_qualification_passed"] is True
    assert manifest["stage5_source_freeze_sha256"] == STAGE5_FREEZE
    assert identity(args.stage5_freeze)["sha256"] == STAGE5_FREEZE
    assert set(manifest["files"]) == set(NAMES)
    inputs = {name: identity(args.stage5_root/name) for name in NAMES}
    assert inputs == manifest["files"] and inputs["INPUTS.json"]["sha256"] == INPUT_SHA
    models = json.loads((args.stage5_root/"INPUTS.json").read_text())
    assert len(models) == 18 and [m["id"] for m in models] == list(range(18))
    lines = [line.split("\t") for line in (args.stage5_root/"RUST_OUTPUT.tsv").read_text().splitlines()]
    assert len(lines) == 54 and all(len(line) == 74 for line in lines)
    decisions = []
    for index, line in enumerate(lines):
        model_id, case = map(int, line[:2])
        assert (model_id, case) == divmod(index, 3)
        anchor = [rational(float(value)) for value in line[2:6]]
        baseline = tuple(map(int, line[6:10]))
        c, bound = rational(float(line[10])), rational(models[model_id]["parameters"][4])
        points = [rational(float(value)) for value in line[41:57]]
        table = [[(points[4*s+2*a], points[4*s+2*a+1]) for a in range(2)] for s in range(4)]
        decision = conservative_improvement(anchor, table, baseline, c, bound, [[0, 0]]*4)
        row = dict(model_id=model_id, case=case, anchor=list(map(str, anchor)), decision=decision.to_mapping())
        decisions.append(row)
        with (args.output/"DECISIONS.partial.jsonl").open("a") as handle:
            handle.write(json.dumps(row, allow_nan=False)+"\n")
    write(args.output/"DECISIONS.json", decisions)
    write(args.output/"SEAL.json", dict(decisions=identity(args.output/"DECISIONS.json"), sources=sources,
        stage5_inputs=inputs, input_manifest=manifest_identity, stage5_source_freeze_sha256=STAGE5_FREEZE,
        oracle_policy_values_parsed=False, training_steps=0, threshold="0", model_errors="0: known fixed model"))
    # Full file hashes were checked earlier; oracle value fields are parsed only now.
    qualification = json.loads((args.stage5_root/"QUALIFICATION.json").read_text())
    assert qualification["passed"] is True and qualification["models"] == 18
    assert qualification["anchor_policy_cases"] == 54 and qualification["decimal_root_solves"] == 576
    assert qualification["exact_rational_linear_cross_checks"] == 48
    assert qualification["input_sha256"] == INPUT_SHA
    assert qualification["executable_sha256"] == manifest["probe_sha256"]
    records = json.loads((args.stage5_root/"DECIMAL_ROOTS.json").read_text())
    assert len(records) == 576
    grouped = {}
    for record in records:
        policy = tuple(record["policy"])
        assert policy in set(itertools.product(range(2), repeat=4))
        assert F(record["residual_max"]) <= F(1, 10**80)
        values = tuple(F(value) for value in record["values"])
        assert len(values) == 4
        grouped.setdefault((record["model_id"], policy), []).append(values)
    assert len(grouped) == 18*16 and all(len(pair) == 2 for pair in grouped.values())
    assert all(max(abs(a-b) for a, b in zip(*pair)) <= ALLOWANCE for pair in grouped.values())
    comparisons = []
    for row in decisions:
        decision = row["decision"]
        baseline, selected = tuple(decision["baseline"]), tuple(decision["policy"])
        before = grouped[(row["model_id"], baseline)][0]
        after = grouped[(row["model_id"], selected)][0]
        observed = [b-a for a, b in zip(before, after)]
        lower = list(map(F, decision["selected_gain_lowers"]))
        actual_error = max(abs(a-F(v)) for a, v in zip(before, row["anchor"]))
        checks = dict(value_not_decreased=all(gain >= -ALLOWANCE for gain in observed),
                      improvement_lowers=all(gain+ALLOWANCE >= bound for gain, bound in zip(observed, lower)),
                      baseline_evaluation=actual_error <= F(decision["baseline_value_error_upper"])+ALLOWANCE,
                      baseline_preserved_when_zero=decision["replacements"] != 0 or baseline == selected)
        result = dict(model_id=row["model_id"], case=row["case"], passed=all(checks.values()), checks=checks,
                      replacements=decision["replacements"], observed_value_changes=list(map(str, observed)),
                      selected_gain_lowers=decision["selected_gain_lowers"], observed_baseline_error=str(actual_error))
        comparisons.append(result)
        with (args.output/"COMPARISONS.partial.jsonl").open("a") as handle:
            handle.write(json.dumps(result, allow_nan=False)+"\n")
    unchanged = sources == {name: identity(source/name) for name in source_names}
    unchanged = unchanged and inputs == {name: identity(args.stage5_root/name) for name in NAMES}
    unchanged = unchanged and manifest_identity == identity(args.input_manifest)
    result = dict(schema="hepta.baseline-guard.stationary-replay.v1", all_passed=unchanged and all(row["passed"] for row in comparisons),
                  case_count=len(comparisons), comparisons=comparisons, source_and_inputs_unchanged=unchanged,
                  sources=sources, stage5_inputs=inputs, input_manifest=manifest_identity,
                  decimal_comparison_allowance=str(ALLOWANCE), independent_root_solves=0, training_steps=0,
                  natural_model_calls=0, natural_quality_improvement_claimed=False,
                  replaced_states=sum(row["replacements"] for row in comparisons),
                  cases_without_replacement=sum(row["replacements"] == 0 for row in comparisons),
                  python=platform.python_version(), elapsed_seconds=time.perf_counter()-started)
    write(args.output/"REPLAY_QUALIFICATION.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("stage5-root", "stage5-freeze", "input-manifest", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = execute(args)
    except Exception as error:
        result = dict(all_passed=False, error=repr(error), traceback=traceback.format_exc())
        write(args.output/"FAILED.json", result)
    print(json.dumps({key: value for key, value in result.items() if key not in ("comparisons", "sources", "stage5_inputs")}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
