"""Run the frozen differentiation identifiability qualification."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np


ROOT = Path(__file__).resolve().parent
PLAN_SHA256 = "184dec7fe81506bd68c51ac38dd229960b7aeea2d2903e02368f8c3c67027560"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verified_plan(root=ROOT):
    root = Path(root)
    path = root / "PLAN.json"
    if sha256(path) != PLAN_SHA256:
        raise ValueError("frozen experiment plan hash differs")
    plan = json.loads(path.read_text())
    manifest_path = root / "SOURCE_MANIFEST.json"
    if sha256(manifest_path) != plan["source_manifest_sha256"]:
        raise ValueError("pinned source manifest hash differs")
    manifest = json.loads(manifest_path.read_text())
    for item in manifest["files"]:
        source = root / item["vendored_path"]
        if source.stat().st_size != item["bytes"] or sha256(source) != item["sha256"]:
            raise ValueError(f"pinned input differs: {item['vendored_path']}")
    return plan, manifest


def run(output):
    plan, manifest = verified_plan()
    if np.__version__ != plan["compute"]["numpy"]:
        raise RuntimeError("exact frozen NumPy version is required")
    # Import executable Hepta copies only after authenticating the frozen inputs.
    from native_layout import run_native_case
    from adamw_layout import analytic_controls, run_adamw_case

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    native, adamw, case_times = [], [], []
    for seed in plan["seeds"]:
        for rank in plan["native_semantic"]["ranks"]:
            name = f"hepta_sgd_seed{seed}_rank{rank}"
            before = time.perf_counter()
            native.append(run_native_case(
                plan, seed, rank, output / name,
                check_owner=seed == plan["seeds"][0] and rank is None,
            ))
            case_times.append(dict(case=name, seconds=time.perf_counter()-before))
    for seed in plan["seeds"]:
        for schedule in plan["adamw_reference"]["schedules"]:
            name = f"numpy_adamw_seed{seed}_{schedule}"
            before = time.perf_counter()
            adamw.append(run_adamw_case(plan, seed, schedule, output / name))
            case_times.append(dict(case=name, seconds=time.perf_counter()-before))
    controls = analytic_controls(plan)
    report = dict(
        schema="hepta.differentiation.identifiability-result.v1",
        status="passed", plan_sha256=PLAN_SHA256,
        source_manifest_sha256=plan["source_manifest_sha256"],
        pinned_research_source_commit=manifest["research_source_commit"],
        pinned_pred1_source_commit=manifest["pred1_original_commit"],
        qualification_code_sha256={
            name: sha256(ROOT / name) for name in (
                "native_layout.py", "adamw_layout.py", "experiment.py",
                "test_identifiability.py", "requirements.txt",
            )
        },
        runtime=dict(python=sys.version, executable=sys.executable,
                     numpy=np.__version__, platform=platform.platform()),
        native_hepta_sgd=native,
        numpy_adamw_reference=adamw,
        analytic_controls=controls,
        case_wall_seconds=case_times,
        experiment_wall_seconds=time.perf_counter()-started,
        counts=dict(
            native_cases=len(native),
            native_matched_events=sum(case["events"] for case in native),
            native_actual_proposals_both_arms=2*sum(case["events"] for case in native),
            adamw_cases=len(adamw),
            adamw_matched_events=sum(case["events"] for case in adamw),
            independent_real_tasks=0,
            production_adoptions=0,
        ),
        claim=plan["claim"], not_claimed=plan["not_claimed"],
        retention="Per-event complete parameters, optimizer moments/clocks, predictions, inputs and raw native producer receipts retained beside this report.",
        cost_scope="Actual selected provider/update counters plus separately counted dense diagnostics; no end-to-end latency, GPU memory or energy claim.",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps(dict(status=result["status"], counts=result["counts"],
                          experiment_wall_seconds=result["experiment_wall_seconds"]),
                     sort_keys=True))
