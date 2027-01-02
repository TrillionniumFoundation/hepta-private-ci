"""One bounded stdlib qualification, reusing immutable R4 point evaluations."""
import argparse
import copy
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time


def read_json(path):
    return json.loads(path.read_text())


def pin(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    bundle, output = Path(args.bundle).resolve(), Path(args.output).resolve()
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    freeze = read_json(bundle / "SOURCE_FREEZE.json")
    observed = {name: pin(bundle / name) for name in freeze["files"]}
    generation = hashlib.sha256(json.dumps(dict(schema=freeze["schema"], files=observed),
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if observed != freeze["files"] or generation != freeze["source_generation"]:
        raise ValueError("complete source/input bytes differ before qualification")
    if (len(os.sched_getaffinity(0)) != 1
            or not 0 < resource.getrlimit(resource.RLIMIT_AS)[0] <= 536870912):
        raise ValueError("one CPU and at most 512 MiB address space")
    pre = dict(schema="hepta.dominance-pre-execution.v1", source_generation=freeze["source_generation"],
        source_freeze=pin(bundle / "SOURCE_FREEZE.json"), source_and_input_files=observed,
        python=platform.python_version(), affinity=sorted(os.sched_getaffinity(0)),
        address_space=resource.getrlimit(resource.RLIMIT_AS), wall_timeout_seconds=60,
        maximum_new_inverse_roots=38, neural_calls=0, automatic_retry=False,
        statistical_test_set_scoring=False, original_runs_read_only=True)
    write(output / "PRE_EXECUTION.json", pre)
    sys.path[:0] = [str(bundle / "support"), str(bundle)]
    from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
    from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery, catalog
    from shared_capture_conditional_selector_v1.return_contract import digest
    from shared_capture_conditional_selector_qualification_v1 import qualification_reference as ref
    from dominance import dominant_plan
    from evaluation import evaluate, validate_evaluation

    bank = read_json(bundle / "inputs/TRAIN_BANK.json")
    estimator = EmpiricalCellEstimator(bank, bank["model_family_generation"],
        bank["collector_source_freeze_sha256"], bank["scorer_source_freeze_sha256"],
        bank["contract_source_sha256"])
    originals = [read_json(bundle / ("inputs/" + name + ".json")) for name in ("normal_0", "normal_1")]
    queries = []
    for value in originals:
        q = json.loads(value["query"]["paid_query_json"])
        q["remaining"] = tuple(q["remaining"])
        paid = PaidQuery(**q)
        law = estimator.condition(paid.capture_id, paid.features)
        if law.report() != value["law"]:
            raise ValueError("actual R4 law reconstruction")
        queries.append(paid)
    all_plans = catalog(queries[0])
    budgets = [(0, 0, 0, 0)] + [tuple(p["physical_cost"]) for p in all_plans if p["image"]]
    rational_cases, unsupported = [], []
    # Exact support checks across original training queries and all six chain endpoints.
    # A one-member cell must remain unsupported after self-exclusion.
    for row in bank["rows"]:
        paid = replace(queries[0], capture_id=row["capture_id"], features=row["features"],
                       past_rgb_sha256=row["past_rgb_sha256"])
        if sum(r["features"]["cell"] == row["features"]["cell"] for r in bank["rows"]) == 1:
            try:
                estimator.condition(paid.capture_id, paid.features)
            except ValueError as error:
                unsupported.append(dict(capture=paid.capture_id, cell=paid.features["cell"], error=str(error)))
                continue
            raise ValueError("singleton self-exclusion was not rejected")
        law = estimator.condition(paid.capture_id, paid.features)
        for budget in budgets:
            bounded = replace(paid, remaining=budget)
            selected, proof = dominant_plan(bounded, law)
            rational_cases.append(dict(capture=paid.capture_id, cell=paid.features["cell"],
                budget=list(budget), selected=selected["key"], proof=proof))
    if len(unsupported) != 1 or len(rational_cases) != 120:
        raise ValueError("original twenty supported training queries and singleton refusal")

    numeric_cases, diagnostic_roots, negative_rejections = [], [], []
    cases = [(0, queries[0].remaining), (1, queries[1].remaining), (0, budgets[3]), (0, budgets[0])]
    root_count = 0
    for index, (origin, budget) in enumerate(cases):
        original, source_paid = originals[origin], queries[origin]
        paid = replace(source_paid, remaining=tuple(budget))
        law = estimator.condition(paid.capture_id, paid.features)
        query_digest = digest(original["query"])
        value = evaluate(paid, law, freeze["source_generation"],
                         observed["inputs/TRAIN_BANK.json"]["sha256"], query_digest)
        validate_evaluation(value, paid, law, freeze["source_generation"],
                            observed["inputs/TRAIN_BANK.json"]["sha256"], query_digest)
        if index == 0:
            for field in ("objective", "gain_bound", "residual_tolerance", "owner_capability"):
                bad = copy.deepcopy(value)
                if field == "objective":
                    bad["evaluation_objective"]["original_prices"]["resource_ticks_per_unit"][0] += 1
                    bad["evaluation_objective_digest"] = digest(bad["evaluation_objective"])
                elif field == "gain_bound":
                    bad["exact_setup_improvement_bounds"][0]["numerator"] = "1"
                elif field == "residual_tolerance":
                    bad["numerical"]["termination_residual_tolerance"] = "1e-20"
                else:
                    bad["owner_commit_eligible"] = True
                try:
                    validate_evaluation(bad, paid, law, freeze["source_generation"],
                        observed["inputs/TRAIN_BANK.json"]["sha256"], query_digest)
                except ValueError:
                    negative_rejections.append(field)
                else:
                    raise ValueError("changed response accepted: " + field)
        root_count += value["numerical"]["completed_roots"]
        feasible = value["feasible_plan_keys"]
        # Reuse prior actual values: generation timing/cost never depended on the cap.
        retained_best = max(feasible, key=lambda k: float(original["decimal_values"][k]))
        if retained_best != value["selected_key"]:
            raise ValueError("retained full-scan ranking disagrees")
        with localcontext() as context:
            context.prec = 110
            old_generation = Decimal(original["decimal_values"][retained_best])
            generation_error = abs(old_generation - Decimal(value["selected_generation_value"]))
            if generation_error > Decimal("1e-65"):
                raise ValueError("retained selected generation value differs")
        if tuple(budget) == source_paid.remaining:
            scan_full = Decimal(original["full_setup_ndu_value"])
        else:
            with localcontext() as context:
                context.prec = 90
                scan_full = ref.inverse(old_generation - ref.dec(Fraction(
                    value["counterfactual_full_scan_fee_ticks"], ref.SCALE)), diagnostic_roots)
        with localcontext() as context:
            context.prec = 110
            gain = Decimal(value["full_setup_ndu_value"]) - scan_full
            lo, hi = [ref.dec(Fraction(int(x["numerator"]), int(x["denominator"])))
                      for x in value["exact_setup_improvement_bounds"]]
            if not lo - Decimal("1e-65") <= gain <= hi + Decimal("1e-65"):
                raise ValueError("new exact-real improvement bounds disagree with Decimal diagnostic")
            residuals = []
            _, rho, lam, _, _, _ = map(ref.dec, ref.PROFILE)
            for root in value["numerical"]["roots"]:
                u, arg = Decimal(root["value"]), Decimal(root["argument"])
                residuals.append(abs((1 + rho) * u + lam * ref.logcosh(u) - arg))
            if max(residuals) > Decimal("1e-65"):
                raise ValueError("independent 110-digit retained-root residual")
        artifact = write(output / ("CASE_%d.json" % index), value)
        numeric_cases.append(dict(index=index, capture=paid.capture_id, budget=list(budget),
            feasible_count=len(feasible), selected=value["selected_key"], response=artifact,
            generation_error=str(generation_error), setup_gain=str(gain),
            improvement_within_exact_bounds=True, maximum_independent_residual=str(max(residuals)),
            new_inverse_roots=9, evaluation_setup_ticks=value["setup_fee_ticks"],
            comparison_scan_setup_ticks=value["counterfactual_full_scan_fee_ticks"]))
    after = {name: pin(bundle / name) for name in freeze["files"]}
    if after != observed or root_count != 36 or len(diagnostic_roots) != 2:
        raise ValueError("unchanged inputs and complete bounded work")
    report = dict(schema="hepta.dominance-qualification.v1", passed=True,
        source_generation=freeze["source_generation"], rational_case_count=len(rational_cases),
        rational_cases=rational_cases, unsupported_self_exclusion=unsupported,
        numerical_cases=numeric_cases, fast_roots=root_count,
        fast_residual_evaluations=root_count * 283,
        diagnostic_comparison_roots=diagnostic_roots,
        diagnostic_comparison_residual_evaluations=len(diagnostic_roots) * 283,
        post_run_diagnostic_H_evaluations=36, diagnostic_work_charged_to_qualification_only=True,
        response_mutation_rejections=negative_rejections,
        original_R4_roots_reexecuted=False, owner_integration_tested=False,
        source_and_inputs_unchanged=True, neural_calls=0, native_calls=0,
        model_updates=0, true_conditional_or_quality_improvement_claim=False,
        elapsed_seconds=time.perf_counter() - started)
    write(output / "RESULT.json", report)
    print(json.dumps({k: report[k] for k in ("schema", "passed", "rational_case_count", "fast_roots",
        "fast_residual_evaluations", "post_run_diagnostic_H_evaluations", "elapsed_seconds")}))


if __name__ == "__main__":
    main()
