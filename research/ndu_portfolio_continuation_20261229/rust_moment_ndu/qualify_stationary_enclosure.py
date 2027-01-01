"""Frozen finite-model enclosure checks against independent high-precision roots."""
import argparse
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import subprocess
import time
import traceback

from decimal_stationary_reference import (
    COMPARISON_ALLOWANCE, POLICIES, PRECISION, action_root, all_policy_roots, dyadic,
)

INPUT_SHA = "2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e"
PRIOR_OUTPUT_SHA = "e9d69a5764074c169b356bbf340d5181bd5a638322b828c0fc6d783d8e938f04"


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")


def contains(interval, value):
    return interval[0]-COMPARISON_ALLOWANCE <= value <= interval[1]+COMPARISON_ALLOWANCE


def pairs(values):
    return [values[i:i+2] for i in range(0, len(values), 2)]


def qualify(probe, inputs, prior_output, output):
    started = time.perf_counter()
    source = inputs.read_bytes()
    assert hashlib.sha256(source).hexdigest() == INPUT_SHA
    (output/"INPUTS.json").write_bytes(source)
    models = json.loads(source)
    assert len(models) == 18 and [m["id"] for m in models] == list(range(18))
    prior_bytes = prior_output.read_bytes()
    assert hashlib.sha256(prior_bytes).hexdigest() == PRIOR_OUTPUT_SHA
    (output/"PRIOR_RUST_OUTPUT.tsv").write_bytes(prior_bytes)
    prior_lines = [line.split("\t") for line in prior_bytes.decode().splitlines()]
    assert len(prior_lines) == 18 and all(len(line) == 20 for line in prior_lines)
    input_rows = []
    for model in models:
        row = [str(model["id"])]+[repr(v) for v in model["parameters"]]
        for state, action in itertools.product(range(4), range(2)):
            row += [repr(model["rewards"][state][action])]+list(map(str, model["counts"][state][action]))
        assert len(row) == 47
        input_rows.append(" ".join(row))
    raw_input = "\n".join(input_rows)+"\n"
    (output/"RUST_INPUT.txt").write_text(raw_input)
    try:
        process = subprocess.run([str(probe)], input=raw_input, text=True, capture_output=True,
                                 check=False, timeout=20)
    except subprocess.TimeoutExpired as error:
        for name, value in [("RUST_OUTPUT.tsv", error.stdout), ("RUST_STDERR.txt", error.stderr)]:
            (output/name).write_bytes(value if isinstance(value, bytes) else (value or "").encode())
        raise
    (output/"RUST_OUTPUT.tsv").write_text(process.stdout)
    (output/"RUST_STDERR.txt").write_text(process.stderr)
    assert process.returncode == 0
    lines = [line.split("\t") for line in process.stdout.splitlines()]
    assert len(lines) == 54 and all(len(line) == 74 for line in lines)
    records, root_records, prior_comparisons = [], [], []
    with localcontext() as context:
        context.prec = PRECISION
        for model in models:
            roots, details = all_policy_roots(model, output)
            root_records.extend(details)
            optimum = [max(root[s] for root in roots) for s in range(4)]
            prior = prior_lines[model["id"]]
            assert int(prior[0]) == model["id"]
            prior_values = [dyadic(float(v)) for v in prior[7:11]]
            prior_bellman = [dyadic(float(v)) for v in prior[11:15]]
            prior_policy = tuple(map(int, prior[15:19]))
            assert prior_policy in POLICIES
            prior_value_error = max(abs(a-b) for a,b in zip(prior_values,optimum))
            prior_policy_loss = max(a-b for a,b in zip(optimum,roots[POLICIES.index(prior_policy)]))
            normal_values, normal_policy, normal_backups = None, None, None
            for case in range(3):
                line = lines[3*model["id"]+case]
                assert (int(line[0]), int(line[1])) == (model["id"], case)
                values = [dyadic(float(v)) for v in line[2:6]]
                policy = tuple(map(int, line[6:10]))
                assert policy in POLICIES
                c, residual, policy_residual, gap, value_bound, loss_bound = map(lambda v: dyadic(float(v)), line[10:16])
                assert all(v.is_finite() for v in values+[c, residual, policy_residual, gap, value_bound, loss_bound])
                bellman, selected, optimal_intervals = (pairs([dyadic(float(v)) for v in line[a:b]])
                    for a, b in [(17,25),(25,33),(33,41)])
                actions = pairs([dyadic(float(v)) for v in line[41:57]])
                points = [dyadic(float(v)) for v in line[57:65]]
                point_bounds = [dyadic(float(v)) for v in line[65:73]]
                if case == 1:
                    assert values == normal_values and policy == tuple(1-a for a in normal_policy)
                    backups = normal_backups
                else:
                    backups = [action_root(model, values, s, a) for s, a in itertools.product(range(4), range(2))]
                    if case == 0:
                        normal_values, normal_policy, normal_backups = values, policy, backups
                        assert values == prior_values and policy == prior_policy
                        assert [float(v).hex() for v in line[2:6]] == [float(v).hex() for v in prior[7:11]]
                    else:
                        assert values == [Decimal(0)]*4 and policy == normal_policy
                true_bellman = [max(backups[2*s:2*s+2]) for s in range(4)]
                true_selected = [backups[2*s+a] for s, a in enumerate(policy)]
                true_residual = max(abs(v-b) for v, b in zip(values, true_bellman))
                true_policy_residual = max(abs(v-b) for v, b in zip(values, true_selected))
                true_gap = max(a-b for a, b in zip(true_bellman, true_selected))
                value_error = max(abs(v-b) for v, b in zip(values, optimum))
                policy_loss = max(a-b for a, b in zip(optimum, roots[POLICIES.index(policy)]))
                dt, rho, lam, _, bound, _ = map(dyadic, model["parameters"])
                checks = dict(action_intervals=all(contains(i,v) for i,v in zip(actions,backups)),
                    action_error_bounds=all(abs(p-v) <= e+COMPARISON_ALLOWANCE for p,v,e in zip(points,backups,point_bounds)),
                    bellman_intervals=all(contains(i,v) for i,v in zip(bellman,true_bellman)),
                    policy_intervals=all(contains(i,v) for i,v in zip(selected,true_selected)),
                    optimum_intervals=all(contains(i,v) for i,v in zip(optimal_intervals,optimum)),
                    contraction=Decimal(1)/(1+dt*(rho-lam)) <= c < 1,
                    bellman_residual=true_residual <= residual+COMPARISON_ALLOWANCE,
                    policy_residual=true_policy_residual <= policy_residual+COMPARISON_ALLOWANCE,
                    greedy_gap=true_gap <= gap+COMPARISON_ALLOWANCE,
                    value_bound=value_error <= value_bound+COMPARISON_ALLOWANCE,
                    policy_bound=policy_loss <= loss_bound+COMPARISON_ALLOWANCE,
                    bounded=0 <= value_bound <= bound and 0 <= loss_bound <= bound,
                    nonvacuous=case != 0 or max(value_bound,loss_bound) <= Decimal("1e-8"),
                    cumulative_work=0 < int(line[16]) <= 100000 and 0 < int(line[73]) <= 1000000)
                record = dict(model_id=model["id"], case=case, passed=all(checks.values()), checks=checks,
                    values=list(map(str,values)), policy=policy, independent_optimum=list(map(str,optimum)),
                    independent_policy_values=list(map(str,roots[POLICIES.index(policy)])),
                    value_error=str(value_error), value_upper=str(value_bound), policy_loss=str(policy_loss),
                    policy_upper=str(loss_bound), independent_backups=list(map(str,backups)),
                    cumulative_work=int(line[16]), solve_work=int(line[73]))
                records.append(record)
                write(output/"COMPARISONS.partial.json", records)
                if case == 0:
                    old_history = list(map(float, prior[19].split(",")))
                    old_residual = max(abs(float(a)-float(b)) for a,b in zip(prior_values,prior_bellman))
                    old_dt, old_rho, old_lam = model["parameters"][:3]
                    old_c = 1/(1+old_dt*(old_rho-old_lam))
                    prior_checks = dict(reference_roots=len(details) == 32,
                        finite=all(math.isfinite(float(v)) for v in prior[2:15]+prior[19].split(",")),
                        root_estimate_nonnegative=float(prior[4]) >= 0,
                        expected_status=prior[1] == "ObservedToleranceMet",
                        history_length=len(old_history) == int(prior[3]),
                        residual=old_residual <= 1e-11 and old_residual == old_history[-1],
                        value_error=prior_value_error <= Decimal("2e-9"),
                        policy_loss=prior_policy_loss <= Decimal("2e-9"),
                        bellman_error=max(abs(a-b) for a,b in zip(prior_bellman,true_bellman)) <= Decimal("2e-11"),
                        selected_gap=true_gap <= Decimal("2e-11"),
                        conditional_value_expression=abs(float(prior[5])-old_residual/(1-old_c)) <= 2e-11,
                        conditional_policy_expression=abs(float(prior[6])-2*old_c*old_residual/(1-old_c)) <= 2e-11,
                        conditional_value_bound=prior_value_error <= dyadic(float(prior[5]))+Decimal("2e-9"),
                        conditional_policy_bound=prior_policy_loss <= dyadic(float(prior[6]))+Decimal("2e-9"))
                    prior_comparisons.append(dict(model_id=model["id"], checks=prior_checks,
                        passed=all(prior_checks.values()), value_error=str(prior_value_error),
                        policy_loss=str(prior_policy_loss)))
                    write(output/"PRIOR_OUTPUT_RECHECK.partial.json", prior_comparisons)
    assert len(root_records) == 576 and len(records) == 54
    rational_checks = sum(record.get("exact_linear_equation_zero") is True for record in root_records)
    assert rational_checks == 48
    write(output/"DECIMAL_ROOTS.json", root_records)
    report = dict(passed=all(r["passed"] for r in records+prior_comparisons), models=18, anchor_policy_cases=54,
        decimal_root_solves=len(root_records), exact_rational_linear_cross_checks=rational_checks,
        comparison_allowance=str(COMPARISON_ALLOWANCE),
        reference_precision_digits=PRECISION, comparisons=records, input_sha256=INPUT_SHA,
        prior_output_sha256=PRIOR_OUTPUT_SHA, prior_v1_run_passed=False,
        new_high_precision_recheck_of_retained_v1_output=prior_comparisons,
        executable_sha256=hashlib.sha256(probe.read_bytes()).hexdigest(), python=platform.python_version(),
        elapsed_seconds=time.perf_counter()-started, training_steps=0)
    write(output/"QUALIFICATION.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--prior-output", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = qualify(args.probe.resolve(), args.inputs, args.prior_output, args.output)
    except Exception as error:
        result = dict(passed=False, error_type=type(error).__name__, error_message=str(error))
        (args.output/"EXCEPTION.txt").write_text(traceback.format_exc())
        write(args.output/"QUALIFICATION.json", result)
    print(json.dumps({k:v for k,v in result.items() if k not in (
        "comparisons", "new_high_precision_recheck_of_retained_v1_output")}))
    raise SystemExit(0 if result["passed"] else 1)
