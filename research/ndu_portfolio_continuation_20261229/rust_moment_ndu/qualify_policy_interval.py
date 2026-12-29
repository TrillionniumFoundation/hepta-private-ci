"""Seal fresh known-model interval choices before reading retained value oracles."""
import argparse
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import time
import traceback

import decimal_stationary_reference as reference

STAGE5 = "497db097dd2d9dfce12fcaafebeb8a933a9ec025ec7726dcb4df017fe4342c95"
INPUT = "2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e"
REFERENCE = "e3c07486df76400ce11f5b2c7d00685465407bcf396068acb7359d8b84a2803c"
NAMES = ("INPUTS.json", "RUST_OUTPUT.tsv", "DECIMAL_ROOTS.json", "QUALIFICATION.json")
ALLOWANCE, TARGET, MARGIN = F(1, 10**65), F.from_float(1e-10), F.from_float(1e-12)


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def rational(word):
    x = float(word)
    assert math.isfinite(x)
    return F.from_float(x)


def execute(args):
    started = time.perf_counter()
    source = Path(__file__)
    reference_path = Path(reference.__file__)
    assert identity(reference_path)["sha256"] == REFERENCE
    before = {str(p): identity(p) for p in (source, reference_path, args.source_freeze,
              args.probe, args.stage5_freeze, args.input_manifest)}
    assert identity(args.stage5_freeze)["sha256"] == STAGE5
    manifest = json.loads(args.input_manifest.read_text())
    assert manifest["schema"] == "hepta.baseline-guard.stage5-inputs.v1"
    assert manifest["stage5_qualification_passed"] is True
    assert manifest["stage5_source_freeze_sha256"] == STAGE5
    inputs = {name: identity(args.stage5_root/name) for name in NAMES}
    assert set(manifest["files"]) == set(NAMES) and inputs == manifest["files"]
    assert inputs["INPUTS.json"]["sha256"] == INPUT
    models = json.loads((args.stage5_root/"INPUTS.json").read_text())
    old = [line.split("\t") for line in (args.stage5_root/"RUST_OUTPUT.tsv").read_text().splitlines()]
    assert len(models) == 18 and [m["id"] for m in models] == list(range(18))
    assert len(old) == 54 and all(len(row) == 74 for row in old)
    lines = []
    for index, row in enumerate(old):
        model_id, case = map(int, row[:2])
        assert (model_id, case) == divmod(index, 3)
        assert all(math.isfinite(float(x)) for x in row)
        model = models[model_id]
        fields = [model_id, case]+model["parameters"]
        for state in range(4):
            for action in range(2):
                fields += [model["rewards"][state][action]]+model["counts"][state][action]
        fields += list(map(int, row[6:10]))
        assert len(fields) == 52
        lines.append(" ".join(map(str, fields)))
    text = "\n".join(lines)+"\n"
    (args.output/"PROBE_INPUT.tsv").write_text(text)
    command = [str(args.probe)]
    probe_started = time.perf_counter()
    try:
        run = subprocess.run(command, input=text, text=True, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired as error:
        for name, value in (("RUST_OUTPUT.tsv", error.stdout), ("RUST_STDERR.txt", error.stderr)):
            (args.output/name).write_bytes(value if isinstance(value, bytes) else (value or "").encode())
        write(args.output/"PROBE_RUN.json", dict(command=command, timed_out=True, timeout_seconds=90,
              elapsed_seconds=time.perf_counter()-probe_started))
        raise
    (args.output/"RUST_OUTPUT.tsv").write_text(run.stdout)
    (args.output/"RUST_STDERR.txt").write_text(run.stderr)
    write(args.output/"PROBE_RUN.json", dict(command=command, returncode=run.returncode, timed_out=False,
          elapsed_seconds=time.perf_counter()-probe_started, executable=identity(args.probe)))
    assert run.returncode == 0
    rows = [line.split("\t") for line in run.stdout.splitlines()]
    assert len(rows) == 54 and all(len(row) == 46 for row in rows)
    decisions = []
    for index, row in enumerate(rows):
        model_id, case = map(int, row[:2])
        assert (model_id, case) == divmod(index, 3)
        sweeps, operations, elapsed = map(int, row[3:6])
        assert 1 <= sweeps <= 512 and 0 < operations <= 2_000_000 and elapsed > 0
        c, width = map(rational, row[6:8])
        assert 0 < c < 1 and c == rational(old[index][10])
        baseline, proposed = tuple(map(int, row[8:12])), tuple(map(int, row[12:16]))
        assert baseline == tuple(map(int, old[index][6:10])) and set(proposed) <= {0, 1}
        gains, flat, advantages = [list(map(rational, row[a:b])) for a, b in ((16, 20), (20, 28), (28, 44))]
        intervals = list(zip(flat[::2], flat[1::2]))
        table = [[advantages[4*s+2*a:4*s+2*a+2] for a in range(2)] for s in range(4)]
        history, eta = [list(map(rational, word.split(","))) for word in row[44:46]]
        bound = rational(models[model_id]["parameters"][4])
        assert len(history) == sweeps+1 and len(eta) == sweeps and all(x >= 0 for x in eta)
        assert history[0] == bound and history[-1] == width and width >= 0
        assert all(b <= a for a, b in zip(history, history[1:]))
        assert all(-bound <= lo <= hi <= 0 and hi-lo <= width for lo, hi in intervals)
        assert row[2] in ("target_width", "stagnation", "sweep_limit")
        assert (row[2] == "target_width") == (width <= TARGET)
        if row[2] == "sweep_limit": assert sweeps == 512
        if row[2] == "stagnation": assert history[-1] == history[-2]
        for s in range(4):
            assert table[s][baseline[s]] == [0, 0] and all(lo <= hi for lo, hi in table[s])
            selected, best = baseline[s], MARGIN
            for a in range(2):
                if a != baseline[s] and table[s][a][0] > best: selected, best = a, table[s][a][0]
            assert proposed[s] == selected and gains[s] == (0 if selected == baseline[s] else best)
        decision = dict(model_id=model_id, case=case, status=row[2], sweeps=sweeps, operations=operations,
            elapsed_ns=elapsed, baseline=baseline, proposed=proposed, gains=list(map(str, gains)),
            intervals=[list(map(str, p)) for p in intervals], advantages=[[list(map(str, p)) for p in r] for r in table],
            width=str(width), width_history=list(map(str, history)), backup_width_history=list(map(str, eta)))
        decisions.append(decision)
    for i in range(18):
        assert {k: v for k, v in decisions[3*i].items() if k not in ("case", "elapsed_ns")} == {
            k: v for k, v in decisions[3*i+2].items() if k not in ("case", "elapsed_ns")}
    write(args.output/"DECISIONS.json", decisions)
    write(args.output/"SEAL.json", dict(decisions=identity(args.output/"DECISIONS.json"), sources=before,
          inputs=inputs, probe_input=identity(args.output/"PROBE_INPUT.tsv"), probe_output=identity(args.output/"RUST_OUTPUT.tsv"),
          oracle_policy_values_parsed=False, training_steps=0, margin=str(MARGIN), target_width=str(TARGET)))
    qualification = json.loads((args.stage5_root/"QUALIFICATION.json").read_text())
    assert qualification["passed"] is True and qualification["decimal_root_solves"] == 576
    assert qualification["executable_sha256"] == manifest["probe_sha256"]
    records = json.loads((args.stage5_root/"DECIMAL_ROOTS.json").read_text())
    assert len(records) == 576 and sum(r.get("exact_linear_equation_zero", False) for r in records) == 48
    grouped = {}
    for record in records:
        assert tuple(record["policy"]) in set(itertools.product(range(2), repeat=4))
        assert 0 <= F(record["residual_max"]) <= F(1, 10**80)
        grouped.setdefault((record["model_id"], tuple(record["policy"])), []).append(record)
    assert len(grouped) == 288 and all(len(pair) == 2 for pair in grouped.values())
    assert all(max(abs(F(a)-F(b)) for a, b in zip(pair[0]["values"], pair[1]["values"])) <= ALLOWANCE for pair in grouped.values())
    cache, comparisons = {}, []
    for row in decisions:
        key = row["model_id"], tuple(row["baseline"])
        first = grouped[key][0]["values"]
        before_values = list(map(F, first))
        after_values = list(map(F, grouped[(row["model_id"], tuple(row["proposed"]))][0]["values"]))
        if key not in cache:
            table = [[F(0), F(0)] for _ in range(4)]
            for s in range(4):
                a = 1-row["baseline"][s]
                root = reference.action_root(models[row["model_id"]], list(map(Decimal, first)), s, a)
                table[s][a] = F(root)-before_values[s]
                with (args.output/"BACKUP_REFERENCES.partial.jsonl").open("a") as handle:
                    handle.write(json.dumps(dict(model_id=row["model_id"], policy=row["baseline"], state=s, action=a, value=str(root)))+"\n")
            cache[key] = table
        changes = [a-b for a, b in zip(after_values, before_values)]
        checks = dict(baseline_enclosed=all(F(lo)-ALLOWANCE <= v <= F(hi)+ALLOWANCE for (lo, hi), v in zip(row["intervals"], before_values)),
            advantages_enclosed=all(F(row["advantages"][s][a][0])-ALLOWANCE <= cache[key][s][a] <= F(row["advantages"][s][a][1])+ALLOWANCE for s in range(4) for a in range(2)),
            nondecrease=all(v >= -ALLOWANCE for v in changes),
            gain_lowers=all(v+ALLOWANCE >= F(g) for v, g in zip(changes, row["gains"])))
        comparison = dict(model_id=row["model_id"], case=row["case"], passed=all(checks.values()), checks=checks,
            replacements=sum(a != b for a, b in zip(row["baseline"], row["proposed"])),
            observed_value_changes=list(map(str, changes)), selected_gain_lowers=row["gains"])
        comparisons.append(comparison)
        with (args.output/"COMPARISONS.partial.jsonl").open("a") as handle: handle.write(json.dumps(comparison)+"\n")
    unchanged = before == {name: identity(Path(name)) for name in before} and inputs == {name: identity(args.stage5_root/name) for name in NAMES}
    result = dict(schema="hepta.stationary-policy-interval.qualification.v1", passed=unchanged and all(r["passed"] for r in comparisons),
        case_count=54, source_and_inputs_unchanged=unchanged, comparisons=comparisons,
        precision_target_met=all(r["status"] == "target_width" for r in decisions),
        replaced_states=sum(r["replacements"] for r in comparisons), cases_with_replacement=sum(r["replacements"] > 0 for r in comparisons),
        nontrivial_improvement_observed=any(any(F(v) > ALLOWANCE for v in r["observed_value_changes"]) for r in comparisons),
        independent_scalar_reference_solves=4*len(cache), reused_policy_root_records=576, new_policy_root_solves=0,
        training_steps=0, natural_model_calls=0, natural_quality_improvement_claimed=False,
        comparison_allowance=str(ALLOWANCE), elapsed_seconds=time.perf_counter()-started)
    assert result["independent_scalar_reference_solves"] == 144
    write(args.output/"QUALIFICATION.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("probe", "source-freeze", "stage5-root", "stage5-freeze", "input-manifest", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try: result = execute(args)
    except Exception as error:
        result = dict(passed=False, error=repr(error), traceback=traceback.format_exc())
        write(args.output/"FAILED.json", result)
    print(json.dumps({k: v for k, v in result.items() if k != "comparisons"}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
