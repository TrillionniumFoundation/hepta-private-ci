"""One frozen actual-source masked-credit replay, without confirmation access."""

import argparse
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import numpy as np

from experiments.verification_cell_verify1.masked_credit import ObservedActionRidge
from experiments.verification_cell_verify1.model_protocol import (
    canonical,
    digest,
    file_sha,
)
from experiments.verification_cell_verify1.software_tasks import execute

from .software_credit_fit import ordinary_svd, predict, save_bound_checkpoint
from .software_credit_metrics import evaluate
from .software_credit_sources import (
    load_sources,
    observations_for,
    read_protocol,
    reconstruct_pairs,
    write_json,
)


def child_cpu_ns():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((value.ru_utime + value.ru_stime) * 1e9)


def cold_use(arm, path, pin, pair, profile, weights, protocol, output, project):
    directory = Path(output) / arm
    request = dict(
        schema="hepta.masked-credit-next-input.v1",
        features=pair["features"],
        task_ids=pair["decision"]["task_ids"],
        feature_profile_sha256=digest(profile),
    )
    write_json(directory / "next_input.json", request)
    started, cpu, children = (
        time.perf_counter_ns(),
        time.process_time_ns(),
        child_cpu_ns(),
    )
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.hepta_cells.software_credit_fit",
            "--checkpoint",
            str(path),
            "--expected-sha",
            pin,
        ],
        input=canonical(request) + "\n",
        text=True,
        capture_output=True,
        timeout=30,
        cwd=project,
        env={
            **os.environ,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        },
    )
    cost = dict(
        wall_ns=time.perf_counter_ns() - started,
        parent_cpu_ns=time.process_time_ns() - cpu,
        child_cpu_ns=child_cpu_ns() - children,
        exit_code=process.returncode,
    )
    (directory / "cold_stdout.json").write_text(process.stdout)
    (directory / "cold_stderr.txt").write_text(process.stderr)
    if process.returncode != 0:
        write_json(directory / "cold_failure.json", cost)
        raise RuntimeError(
            "fresh-process cold restoration failed; original logs retained"
        )
    response = json.loads(process.stdout)
    if (
        response["input_sha256"] != digest(request)
        or response["checkpoint_sha256"] != pin
    ):
        raise ValueError("cold next input or checkpoint substituted")
    expected = dict(
        parent=predict(protocol["parent"], pair["features"], request["task_ids"]),
        updated=predict(weights, pair["features"], request["task_ids"]),
    )
    for stage in expected:
        if (
            not np.allclose(
                response[stage]["raw_scores"],
                expected[stage]["raw_scores"],
                atol=1e-12,
                rtol=1e-12,
            )
            or response[stage]["selected_index"] != expected[stage]["selected_index"]
        ):
            raise ValueError("cold next-use prediction differs from warm state")
    actual, started, cpu, children = (
        [],
        time.perf_counter_ns(),
        time.process_time_ns(),
        child_cpu_ns(),
    )
    # Actual outcomes are produced only after the predictor process has exited.
    for stage in ("parent", "updated"):
        index = response[stage]["selected_index"]
        outcome = execute(pair["cases"][index])
        if outcome["goal_error"] != pair["actual_outcomes"][index]:
            raise ValueError(
                "actual program replay differs from original authenticated outcome"
            )
        actual.append(
            dict(
                stage=stage,
                selected_index=index,
                outcome=outcome,
                original_outcome_sha256=pair["original_outcome_sha256"][index],
            )
        )
    program_cost = dict(
        wall_ns=time.perf_counter_ns() - started,
        parent_cpu_ns=time.process_time_ns() - cpu,
        child_cpu_ns=child_cpu_ns() - children,
        actual_subprocess_executions=len(actual),
        new_independent_source_units=0,
    )
    write_json(directory / "actual_program_replays.json", actual)
    result = dict(
        response=response,
        process_cost=cost,
        program_cost=program_cost,
        actual_program_outcomes=[r["outcome"]["goal_error"] for r in actual],
        original_outcomes_reproduced=True,
        parent_and_updated_predictions_reproduced=True,
    )
    write_json(directory / "COLD_RESULT.json", result)
    return result


def run(args):
    started, cpu, children = (
        time.perf_counter_ns(),
        time.process_time_ns(),
        child_cpu_ns(),
    )
    project, out = Path(__file__).resolve().parents[2], Path(args.output).resolve()
    protocol = read_protocol(args.protocol, args.protocol_sha)
    out.mkdir(parents=True, exist_ok=False)
    (out / "PROTOCOL.json").write_bytes(Path(args.protocol).read_bytes())
    sources = {
        str(path.relative_to(project)): file_sha(path)
        for base in (
            project / "scripts/hepta_cells",
            project / "experiments/verification_cell_verify1",
        )
        for path in sorted(base.glob("*.py"))
    }
    write_json(out / "SOURCE.json", sources)
    write_json(
        out / "EXECUTION.json",
        dict(
            argv=sys.argv,
            protocol_sha256=args.protocol_sha,
            python=sys.version,
            executable=sys.executable,
            numpy=np.__version__,
            platform=platform.platform(),
            source_sha256=digest(sources),
            environment={
                key: os.environ.get(key)
                for key in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
            source_seal_before_reconstruction=True,
        ),
    )
    rows, operations, bundle, source_audit = load_sources(
        args.pilot, protocol, project, out
    )
    write_json(out / "SOURCE_AUDIT.json", source_audit)
    pairs, profile, reconstruction_cost = reconstruct_pairs(
        rows, operations, bundle, protocol
    )
    write_json(out / "FEATURE_PROFILE.json", profile)
    write_json(out / "PAIRS.json", pairs)
    parent = np.asarray(protocol["parent"], dtype=np.float64)
    parent_metrics = {split: evaluate(parent, pair)[0] for split, pair in pairs.items()}
    results, parameters = {}, {}
    for arm in ("selected_only", "ordinary_same_mask_svd", "full_oracle"):
        observations = observations_for(
            pairs["train"], digest(profile), full_oracle=arm == "full_oracle"
        )
        begin, fit_cpu, model = time.perf_counter_ns(), time.process_time_ns(), None
        if arm == "ordinary_same_mask_svd":
            weights, fit = ordinary_svd(
                observations,
                parent=protocol["parent"],
                regularization=1.0,
                actions=protocol["actions"],
                profile=digest(profile),
            )
        else:
            model = ObservedActionRidge(
                width=6,
                actions=protocol["actions"],
                feature_profile=digest(profile),
                parent=protocol["parent"],
                regularization=1.0,
            )
            for row in observations:
                model.observe(row)
            weights = model.solve()
            fit = dict(model.cost)
        fit["complete_fit_cpu_ns"] = time.process_time_ns() - fit_cpu
        fit["complete_fit_wall_ns"] = time.perf_counter_ns() - begin
        begin, store_cpu = time.perf_counter_ns(), time.process_time_ns()
        path, pin = save_bound_checkpoint(
            out / arm,
            model=model,
            observations=observations,
            weights=weights,
            profile=profile,
            protocol=protocol,
        )
        store = dict(
            cpu_ns=time.process_time_ns() - store_cpu,
            wall_ns=time.perf_counter_ns() - begin,
            files={
                p.name: dict(bytes=p.stat().st_size, sha256=file_sha(p))
                for p in sorted(path.parent.iterdir())
            },
        )
        metrics = {}
        for split, cohort in pairs.items():
            metrics[split], predictions = evaluate(weights, cohort)
            write_json(path.parent / (split + "_predictions.json"), predictions)
        cold = cold_use(
            arm,
            path,
            pin,
            pairs["development"][0],
            profile,
            weights,
            protocol,
            out,
            project,
        )
        parameters[arm] = weights
        results[arm] = dict(
            visible_training_feedback=len(observations),
            unique_feedback_source_sha256=digest(
                sorted(r["outcome_sha256"] for r in observations)
            ),
            original_unchosen_target_handling="None; absent from Gram and RHS"
            if arm != "full_oracle"
            else "both actual outcomes; twice the feedback",
            parameters_before_sha256=digest(parent.tolist()),
            parameters_after_sha256=digest(weights.tolist()),
            parameter_l2_change=float(np.linalg.norm(weights - parent)),
            inference_parameters=14,
            fit_cost=fit,
            checkpoint_cost=store,
            metrics=metrics,
            cold_next_use=cold,
        )
    equivalence = dict(
        maximum_parameter_difference=float(
            np.max(
                np.abs(
                    parameters["selected_only"] - parameters["ordinary_same_mask_svd"]
                )
            )
        ),
        numerical_equal=bool(
            np.allclose(
                parameters["selected_only"],
                parameters["ordinary_same_mask_svd"],
                atol=1e-12,
                rtol=1e-12,
            )
        ),
        same_visible_feedback=results["selected_only"]["unique_feedback_source_sha256"]
        == results["ordinary_same_mask_svd"]["unique_feedback_source_sha256"],
        interpretation="Same unique ridge solution and information; no cell-specific learning advantage",
    )
    if not equivalence["numerical_equal"] or not equivalence["same_visible_feedback"]:
        raise ValueError("independent ordinary same-mask control differs")
    result = dict(
        schema="hepta.masked-credit-software-replay-result.v1",
        status="MECHANISM_REPLAY_COMPLETE",
        qualification="DESCRIPTIVE_ONLY_NO_ADOPTION_OR_AUTHORITY",
        protocol_sha256=args.protocol_sha,
        parent=parent_metrics,
        arms=results,
        ordinary_equivalence=equivalence,
        source_audit=source_audit,
        pair_reconstruction_cost=reconstruction_cost,
        new_encoder_forwards=0,
        newly_acquired_training_feedback=0,
        new_independent_source_units=0,
        actual_program_replay_executions=6,
        training_source_pairs=12,
        development_source_pairs=12,
        visible_training_feedback=dict(
            selected_only=12, ordinary_same_mask_svd=12, full_oracle=24
        ),
        complete_run_cost=dict(
            parent_cpu_ns=time.process_time_ns() - cpu,
            child_cpu_ns=child_cpu_ns() - children,
            wall_ns=time.perf_counter_ns() - started,
            final_result_serialization_excluded=True,
        ),
        accounting="Phase timings are nested diagnostics, not additive with complete-run totals; original reused costs are separate",
        source_limitation=protocol["source_reuse_limitation"],
        confirmation_rows_loaded=0,
    )
    write_json(out / "RESULT.json", result)
    files = {
        str(p.relative_to(out)): dict(bytes=p.stat().st_size, sha256=file_sha(p))
        for p in sorted(out.rglob("*"))
        if p.is_file()
    }
    write_json(
        out / "MANIFEST.json",
        dict(schema="hepta.masked-credit-replay-evidence.v1", files=files),
    )
    print(
        canonical(
            dict(
                status=result["status"],
                ordinary_equivalence=equivalence,
                development={
                    name: r["metrics"]["development"] for name, r in results.items()
                },
            )
        )
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pilot", "protocol", "protocol-sha", "output"):
        parser.add_argument("--" + name, required=True)
    run(parser.parse_args())
