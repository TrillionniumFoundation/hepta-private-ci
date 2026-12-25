"""Compare the complete 1024-case replay once, without labels or new selection."""
import argparse
import json
from pathlib import Path
import platform
import time
import traceback
import numpy as np
import checkpoint_admission
import replay_admission
import replay_compare_case
import replay_dependencies
from replay_inputs import COUNT, PANELS, ROUTES, identity, pins, source_identity, write_json


def aggregate(cases):
    summary = {}
    for panel in PANELS:
        for mode in (0, 1):
            selected = [r for r in cases if r["panel"] == panel and r["mode"] == mode and "errors" in r]
            item = {"completed_comparisons": len(selected), "passed_comparisons": sum(r["passed"] for r in selected)}
            for name, key in (("reference", "generation"), ("native", "native_generation")):
                item[name+"_depth_counts"] = np.bincount([r[key] for r in selected], minlength=3).tolist()
                route_key = "route" if name == "reference" else "native_route"
                item[name+"_route_counts"] = [sum(tuple(r[route_key]) == route for r in selected) for route in ROUTES]
            summary[panel+"_"+("sampled" if mode == 0 else "greedy")] = item
    complete = [r for r in cases if "errors" in r]
    reference = {"cases": len(complete), "refinements": sum(r["generation"] for r in complete),
        "qvi_tick_examples": sum(r["reference_spy_counts"]["tick_calls"] for r in complete),
        "controller_calls": sum(r["reference_spy_counts"]["actor_calls"] for r in complete),
        "charged_units": sum(r["charged_units"] for r in complete),
        "initialization_calls": sum(r["reference_spy_counts"]["initial_calls"] for r in complete),
        "paired_head_calls": sum(r["reference_spy_counts"]["head_calls"] for r in complete)}
    native = {"cases": len(complete), "refinements": sum(r["native_generation"] for r in complete),
        "qvi_tick_examples": sum(r["native_counts"]["executed_ticks"] for r in complete),
        "controller_calls": sum(r["native_counts"]["controller_calls"] for r in complete),
        "charged_units": sum(r["native_charged_units"] for r in complete),
        "initialization_calls": sum(r["native_counts"]["initialization_calls"] for r in complete),
        "paired_head_calls": sum(r["native_counts"]["paired_head_calls"] for r in complete)}
    margins = [m for c in complete for m in [c["token_cdf_margin"], *c["control_cdf_margins"]]]
    return {"panels": summary, "reference_totals": reference, "native_totals": native,
        "historical_expected_totals": pins()["historical_totals"],
        "all_totals_match_original": reference == native == pins()["historical_totals"],
        "minimum_observed_cdf_margin": min((m["reference_margin"] for m in margins), default=None),
        "maximum_observed_cdf_gap": max((m["maximum_cdf_difference"] for m in margins), default=None),
        "cdf_diagnostics": len(margins), "cdf_margins_not_exceeding_gap": sum(
            not m["reference_margin_exceeds_cdf_difference"] for m in margins)}


def run(args, receipt):
    source_sha = source_identity()
    preparation, payload, native_run, inputs, history = replay_admission.admit(args, source_sha)
    support, Checks, modules, environment = replay_dependencies.admit(args.study)
    study = modules[0]
    reference_identity = study.source_identity()
    descriptor_raw = args.models.read_bytes()
    entries = json.loads(descriptor_raw)
    if (type(entries) is not list or len(entries) != 2 or [e.get("panel") for e in entries] != list(PANELS)
            or any(set(e) != {"panel", "export", "run", "previous_run", "native_results"} for e in entries)):
        raise ValueError("Two original trained model descriptors required")
    (args.output/"MODELS.original.json").write_bytes(descriptor_raw)
    receipt.update(source_manifest_sha256=source_sha, source_freeze_commit=payload["source_freeze_commit"],
        reference_science_manifest_sha256=modules[-1], reference_source_sha256=reference_identity,
        environment=environment, model_descriptor=identity(descriptor_raw),
        package_file_manifest=preparation["package_file_manifest"], native_file_manifest_sha256=args.native_manifest_sha256,
        native_run=identity((args.native/"RUN.json").read_bytes()), unchanged_binary_sha256=native_run["binary_sha256"])
    models, cases = [], receipt["cases"]
    for entry in entries:
        panel = entry["panel"]
        export, current, previous = (Path(entry[k]).resolve() for k in ("export", "run", "previous_run"))
        expected = pins()["models"][panel]
        if identity((export/"EXPORT_MANIFEST.json").read_bytes())["sha256"] != expected["export_manifest_sha256"]:
            raise ValueError("Original model export identity differs")
        admitted, archive_records = checkpoint_admission.admitted_model(support, export, current, previous, panel, study)
        parameters, mean, binding, manifest, encoder_digest = admitted
        if binding != expected["binding"] or manifest["control_sha256"] != expected["control_sha256"]:
            raise ValueError("Original trained model provenance differs from validation")
        models.append({"panel": panel, "binding": binding, "export_manifest_sha256": expected["export_manifest_sha256"],
            "all_parameter_words_exact": True, "original_240_and_120_step_archive_identities_verified": True,
            "checkpoint_archive_admissions": archive_records, "dataset_members_decompressed": False})
        for row in range(COUNT):
            initial_digest = None
            for mode in (0, 1):
                name = f"case{row:03d}_mode{mode}"
                directory = args.output/panel/name
                directory.mkdir(parents=True, exist_ok=False)
                request = (args.prepared/"native_package"/"requests"/(name+".hcsni")).read_bytes()
                raw = (args.native/panel/(name+".stdout.json")).read_bytes()
                (directory/"request.original.hcsni").write_bytes(request)
                (directory/"native.original.json").write_bytes(raw)
                receipt["reference_lazy_forward_attempts"] += 1
                try:
                    record, initial_digest = replay_compare_case.compare(json.loads(raw), request, inputs, row, mode,
                        parameters, mean, binding, manifest, encoder_digest, initial_digest,
                        modules, support, Checks, history[panel, mode], directory)
                except Exception as error:
                    record = {"passed": False, "error": repr(error), "traceback": traceback.format_exc()}
                record.update(panel=panel, row=row, index=int(inputs["indices"][row]), mode=mode,
                              request=identity(request), native_stdout=identity(raw))
                write_json(directory/"COMPARISON.json", record)
                cases.append(record)
                receipt["completed_cases"] = len(cases)
    replay_dependencies.unchanged(study, reference_identity)
    if source_identity() != source_sha:
        raise ValueError("Replay source changed during comparison")
    summary = aggregate(cases)
    errors = [v for c in cases for v in c.get("errors", {}).values()]
    receipt.update(models=models, coverage=summary, status="passed" if len(cases) == 1024
        and all(c["passed"] for c in cases) and summary["all_totals_match_original"] else "failed",
        maximum_scaled_error=max((r["max_scaled"] for r in errors), default=None),
        compared_continuous_coordinates=sum(r["coordinates"] for r in errors),
        failed_cases=sum(not c["passed"] for c in cases),
        native_png_files=sum("native_png" in c for c in cases), automatic_retry=False)


def main():
    parser = argparse.ArgumentParser()
    for name in ("validation-archive", "prepared", "native", "study", "models", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--native-manifest-sha256", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    receipt = {"schema": "hepta.native-validation-replay.comparison.v1", "status": "running",
        "planned_cases": 1024, "completed_cases": 0, "cases": [], "fixed_scaled_tolerance": 1e-10,
        "python": platform.python_version(), "reference_lazy_forward_attempts": 0,
        "optimizer_updates": 0, "candidate_selection": False, "confirmation_rows_read": 0,
        "labels_targets_rewards_arrays_loaded": False, "full_digits_dataset_opened": False,
        "scope": "retained seed17 validation only; full400 state at visited decisions and terminal, not every internal tick",
        "universal_bitwise_equivalence_claimed": False,
        "cdf_scope": "original realized common uniforms only; no manufactured near-boundary samples",
        "native_core_changes": 0, "new_native_unit_tests": 0}
    try:
        run(args, receipt)
    except Exception as error:
        receipt.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    finally:
        receipt["wall_seconds"] = time.perf_counter()-started
        write_json(args.output/"COMPARISON.json", receipt)
        files = {str(p.relative_to(args.output)): identity(p.read_bytes()) for p in sorted(args.output.rglob("*")) if p.is_file()}
        write_json(args.output/"FILE_MANIFEST.json", {"files": files})
        print(json.dumps({k: v for k, v in receipt.items() if k not in ("cases", "reference_source_sha256")}, sort_keys=True))
    if receipt["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
