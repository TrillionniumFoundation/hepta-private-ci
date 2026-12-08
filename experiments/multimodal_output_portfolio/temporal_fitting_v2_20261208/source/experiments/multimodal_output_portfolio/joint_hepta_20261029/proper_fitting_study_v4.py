"""Complete post-training conditional-law evaluation on the frozen population.

The learned checkpoint stays in the same private cloud execution as its fit.
No private-input mount, public weight upload, DEV selection, or changed decoder
is needed to evaluate it. Every declared case must complete before a cohort is
reported as complete; partial output is retained on failure.
"""

import math
from pathlib import Path
import time

from .contract import digest
from .proper_fitting_evaluate_v4 import evaluate_case
from .proper_fitting_plan_v4 import (
    ANCESTORS, ARMS, DELIVERY_DRAWS, DEV_SOURCES, SUBSETS, UPDATES,
    development_case, identity, run_id,
)
from .proper_fitting_worker_v4 import sha, validate_model, write_json


SCHEMA = "hepta.conditional-law-complete-cohort.v4"
INITIAL_OWNER_ARM = ARMS[0]


def plan(ancestor, arm, *, qualification=False, initial=False):
    if (ancestor not in dict(ANCESTORS) or arm not in ARMS
            or type(qualification) is not bool or type(initial) is not bool
            or initial and (qualification or arm != INITIAL_OWNER_ARM)):
        raise ValueError("Evaluation snapshot is outside its complete declared population")
    sources = (0,) if qualification else tuple(range(DEV_SOURCES))
    cases = tuple(development_case(source_id, subset, qualification=qualification)
                  for source_id in sources for subset in SUBSETS)
    return {"schema": SCHEMA + ".plan", "ancestor": ancestor, "arm": arm,
        "snapshot": "qualification_after_one_update" if qualification else ("initial" if initial else "final"),
        "run_id": run_id(ancestor, arm), "qualification": qualification,
        "completed_updates": 1 if qualification else (0 if initial else UPDATES),
        "cases": list(cases), "source_ids": list(sources), "subsets": list(SUBSETS),
        "expected_cases": len(cases), "expected_latent_paths": 32 * len(cases),
        "expected_bundles": DELIVERY_DRAWS * len(cases),
        "expected_media_files": 4 * DELIVERY_DRAWS * len(cases),
        "training_and_checkpoint_decisions_complete_before_DEV": not qualification,
        "initial_snapshot_has_one_predeclared_owner_run": initial,
        "model_optimizer_updates_during_evaluation": False}


def scalar_metrics(result):
    """Retain complete per-case metrics, including undefined known-law cells."""
    out = {"joint_kernel_K4": result["joint_kernel_U_statistic_K4"]}
    for k, value in result["normalized_joint_log_mean_emission"].items():
        out["joint_log_mean_K" + k] = value
    for name, values in result["text"].items():
        out[name + "_Brier_U"] = values["unbiased_Brier"]["unbiased_pair_squared_error"]
        calibration = values["known_law_calibration"]
        out[name + "_known_law_L2_U"] = None if calibration is None else calibration["unbiased_pair_squared_error"]
        out[name + "_outside_task_mass"] = values["outside_four_task_classes_mass"]
        for k, value in values["finite_particle_log_score_by_K"].items():
            out[name + "_log_mean_K" + k] = value
    deliveries = result["deliveries"]
    if len(deliveries) != DELIVERY_DRAWS:
        raise ValueError("A partial actual delivery population cannot enter evaluation")
    for name in ("image", "audio", "video"):
        out[name + "_MSE"] = math.fsum(row["media_MSE"][name] for row in deliveries) / len(deliveries)
        observed = sum(row["known_coordinate_diagnostics"][name]["public_known_coordinates"] for row in deliveries)
        mismatches = sum(row["known_coordinate_diagnostics"][name]["known_integer_mismatches"] for row in deliveries)
        out[name + "_known_integer_mismatch_rate"] = mismatches / observed if observed else None
    for head, name in enumerate(("shape", "tone")):
        out[name + "_actual_accuracy"] = math.fsum(row["text_correct"][head] for row in deliveries) / len(deliveries)
    if any(value is not None and not math.isfinite(value) for value in out.values()):
        raise ArithmeticError("Nonfinite complete-cohort metric; retain failure, do not drop the cell")
    return out


def validate_rows(rows, expected):
    """Reject duplicated, replaced, reordered, or incomplete conditional tasks."""
    cases = expected["cases"]
    if len(rows) != len(cases):
        raise ValueError("The complete model cohort has missing or extra rows")
    for row, case in zip(rows, cases, strict=True):
        if (row["case"] != case or row["case_id"] != identity(case)
                or row["actual_latent_particle_paths"] != 32
                or row["actual_bundles"] != DELIVERY_DRAWS
                or row["actual_generation_media_files"] != DELIVERY_DRAWS * 4):
            raise ValueError("A conditional task or its complete actual output population changed")
    return {"complete_cases": len(rows),
        "actual_latent_paths": sum(row["actual_latent_particle_paths"] for row in rows),
        "actual_bundles": sum(row["actual_bundles"] for row in rows),
        "actual_media_files": sum(row["actual_generation_media_files"] for row in rows)}


def evaluate_model(model, ancestor, arm, output, *, checkpoint_receipt,
                   qualification=False, initial=False):
    started, cpu = time.perf_counter(), time.process_time()
    expected = plan(ancestor, arm, qualification=qualification, initial=initial)
    before = validate_model(model)
    if (checkpoint_receipt["completed_updates"] != expected["completed_updates"]
            or checkpoint_receipt["model_execution_sha256"] != digest(before)
            or checkpoint_receipt["arm"] != arm
            or checkpoint_receipt["bindings"]["ancestor"] != ancestor
            or checkpoint_receipt["bindings"]["run_id"] != run_id(ancestor, arm)):
        raise ValueError("Evaluation is not bound to the declared complete checkpoint")
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {**expected, "checkpoint_receipt": checkpoint_receipt})
    rows = []
    for case in expected["cases"]:
        directory = f"SOURCE-{case['source_id']:02d}-MASK-{case['subset']:02d}"
        result = evaluate_case(model, case["source_id"], case["subset"], root / directory,
                               qualification=qualification)
        rows.append({"case": case, "case_id": identity(case), "directory": directory,
            "result_sha256": sha(root / directory / "RESULT.json"), "metrics": scalar_metrics(result),
            **{key: result[key] for key in ("actual_latent_particle_paths", "actual_bundles", "actual_generation_media_files")}})
        if case["subset"] == SUBSETS[-1]:
            print(f"conditional-evaluation {ancestor} {expected['snapshot']} source={case['source_id']} complete_cases={len(rows)}", flush=True)
    counts = validate_rows(rows, expected)
    if validate_model(model) != before:
        raise ValueError("Read-only full-cohort evaluation changed the model or execution flags")
    inventory = {p.relative_to(root).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
                 for p in sorted(root.rglob("*")) if p.is_file()}
    media = sum(Path(name).suffix in {".png", ".apng", ".wav", ".txt"} for name in inventory)
    if media != counts["actual_media_files"]:
        raise ValueError("Complete cohort inventory does not match all actual media")
    write_json(root / "ALL_FILES.json", {"files": inventory, "complete_before_cohort_receipt": True})
    result = {"schema": SCHEMA, "status": "complete", "plan_sha256": sha(root / "PLAN.json"),
        "ancestor": ancestor, "arm": arm, "snapshot": expected["snapshot"], "qualification": qualification,
        "checkpoint_receipt": checkpoint_receipt, "rows": rows, **counts,
        "all_files_sha256": sha(root / "ALL_FILES.json"), "model_execution_sha256": digest(before),
        "underlying_source_count": len(expected["source_ids"]),
        "all_masks_draws_and_particles_remain_inside_source_block": True,
        "negative_U_statistics_retained": True, "complete_measured_failure_population_required": True,
        "global_NDU_or_exact_marginal_likelihood_claimed": False,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_receipt": time.perf_counter() - started}
    write_json(root / "COHORT.json", result)
    return result
