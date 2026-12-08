"""Real branch/static collection, source-CV public fitting and sealed CAL.

All runtime invocations are actually executed and priced from entry to return.
Public ridge selection remains an offline branch-table diagnostic: no claim of
deployed query cost or physical-gradient identification is made.
"""

from dataclasses import asdict
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

from .sampled_branch_analysis_v3 import PRIMARY, analyze_calibration, fit_train_predictors, select_global_static
from .sampled_branch_dataset_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256, identity
from .sampled_branch_study_v3 import StudyPlan
from .sampled_branch_worker_v3 import _cpu, _json, _sha, _verify_actual_record, load_sampled_ancestor, reconstruct_public_prefix, verify_source


SCHEMA = "hepta.sampled-innovation.actual-headroom.v3"
PROTOCOL = Path(__file__).parent / "closure_v3/SAMPLED_INNOVATION_HEADROOM_PROTOCOL_V3.json"


def _collect(cases, models, data, output, label, *, prefix_bindings):
    import torch
    from .mechanism_data import batch
    from .runtime import TARIFF
    from .sampled_execution_contract_v3 import RestorationObserver
    from .sampled_random_streams_v3 import SampledSeedPlan
    from .sampled_runtime_v3 import execute_sampled

    rows, representatives = [], {}
    with (output / (label + "_ROWS.jsonl")).open("x") as stream:
        for index, case in enumerate(cases):
            cache_key = (case.data_role, case.source_id)
            if cache_key not in data:
                public, target = batch([case.source_id], case.source_namespace)
                public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
                data[cache_key] = (public, RestorationObserver(target, namespace=case.source_namespace, source_id=case.source_id))
            public, observer = data[cache_key]
            case_id = case.case_id; directory = output / "episodes" / case_id
            invocation_wall, invocation_cpu = time.perf_counter(), _cpu()
            with torch.no_grad():
                episode = execute_sampled(models[case.ancestor], public, observer, directory,
                    seed=case.seeds.policy_seed, source_id=case.source_id, initial_credits=140, horizon=2,
                    strategy="stop0" if case.phase == "CAL_STOP0" else "fixed", fixed_actions=case.actions,
                    sampled_seed_plan=SampledSeedPlan(**asdict(case.seeds)), resource_observation="logical_zero")
            cpu, wall = _cpu() - invocation_cpu, time.perf_counter() - invocation_wall
            record = episode.record
            cost = record["service_cost"] + TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall
            complete_return = record["observed_utility"] - cost
            if cpu < 0 or wall < 0 or complete_return > record["net_with_audit_close"] + 1e-12:
                raise ValueError("Complete invocation meter cannot omit its inner measured interval")
            prefix_state = (record["actions"][1]["before_state_sha256"]
                            if case.conditional and len(record["actions"]) >= 2 else None)
            if prefix_state is not None:
                bound = (record["input_sha256"], record["model_execution_snapshot_sha256"],
                         record["profile_sha256"], prefix_state)
                if prefix_bindings.setdefault(case.prefix_key, bound) != bound:
                    raise ValueError("Observed prefix depends on its future draw or continuation choice")
                representatives.setdefault(case.prefix_key, case)
            row = {"schema": SCHEMA, "case_id": case_id, "case": case.declaration(),
                "trajectory_sha256": _sha(directory / "TRAJECTORY.json"),
                "profile_sha256": record["profile_sha256"], "parameter_snapshot_sha256": record["parameter_snapshot_sha256"],
                "model_execution_sha256": record["model_execution_snapshot_sha256"],
                "public_sha256": record["input_sha256"], "prefix_state_sha256": prefix_state,
                "artifact_sha256": record["artifact_sha256"], "failure": record["failure"],
                "observed_utility": record["observed_utility"], "service_cost": record["service_cost"],
                "net_return": record["net_return"], "net_with_audit_close": record["net_with_audit_close"],
                "service_only_return": record["service_only_return"], "invocation_cpu_seconds": cpu,
                "invocation_wall_seconds": wall, "full_invocation_cost": cost,
                "full_invocation_return": complete_return,
                "physical_tariff": dict(record["profile"]["physical_tariff"]),
                "deployed_public_predictor_queried": False}
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"); stream.flush(); rows.append(row)
            if (index + 1) % 1000 == 0 or index + 1 == len(cases):
                print(json.dumps({"stage": label, "completed": index + 1, "planned": len(cases)}), flush=True)
    if [r["case_id"] for r in rows] != [c.case_id for c in cases]:
        raise ValueError("A complete ordered request population was not retained")
    return rows, representatives


def _features(representatives, models, data, output, label):
    import torch
    from .model import tensor_digest

    result, history = {}, {}
    for key, case in representatives.items():
        feature = reconstruct_public_prefix(models[case.ancestor], data[(case.data_role, case.source_id)][0],
                                            case, output / "episodes" / case.case_id)
        if feature is None:
            raise ValueError("An available prefix disappeared during public-only reconstruction")
        source_key = (case.data_role, case.source_id, case.ancestor)
        if history.setdefault(source_key, feature["input_history_sha256"]) != feature["input_history_sha256"]:
            raise ValueError("Input/history view leaked the realized prefix draw")
        result[key] = feature
    path = output / (label + "_PUBLIC_FEATURES.pt")
    torch.save({"schema": "hepta.sampled-innovation.public-feature-table.v3", "rows": list(result.values())}, path)
    reopened = torch.load(path, weights_only=True, map_location="cpu")
    if tensor_digest(reopened["rows"]) != tensor_digest(list(result.values())):
        raise ValueError("Actual public feature table changed on readback")
    return result


def verify_study_outputs(output, cases, rows):
    """Re-read every actual trajectory, output and complete-invocation settlement."""
    from .budget_v3 import FEES, MINIMUM_BUDGET

    by_id = {case.case_id: case for case in cases}
    if len(by_id) != len(cases) or {r["case_id"] for r in rows} != set(by_id) or len(rows) != len(cases):
        raise ValueError("Output population is not the exact frozen Cartesian plan")
    for row in rows:
        case = by_id[row["case_id"]]; directory = output / "episodes" / row["case_id"]
        if _sha(directory / "TRAJECTORY.json") != row["trajectory_sha256"] or row["case"] != case.declaration():
            raise ValueError("Row/plan/actual trajectory identities disagree")
        record = json.loads((directory / "TRAJECTORY.json").read_text())
        close = _verify_actual_record(directory, record)
        if (record["sampled_seed_plan"] != asdict(case.seeds) or record["profile"]["resource_observation"] != "logical_zero"
                or record["fixed_actions"] != list(case.actions) or record["budget"]["initial_service_credits"] != 140
                or record["profile"]["horizon"] != 2):
            raise ValueError("Actual runtime changed the information, streams, budget or planned actions")
        for metric in ("net_return", "service_only_return", "service_cost", "observed_utility", "failure", "artifact_sha256"):
            if row[metric] != record[metric]:
                raise ValueError("Compact analysis row differs from actual record: " + metric)
        if row["net_with_audit_close"] != close["net_with_audit_close"]:
            raise ValueError("Compact audit-close return differs")
        tariff = record["profile"]["physical_tariff"]
        expected_cost = (record["service_cost"] + tariff["cpu_second"] * row["invocation_cpu_seconds"]
                         + tariff["wall_second"] * row["invocation_wall_seconds"])
        if (row["full_invocation_cost"] != expected_cost
                or row[PRIMARY] != record["observed_utility"] - expected_cost):
            raise ValueError("Full invocation fee arithmetic changed")
        if record["failure"] is None:
            required = MINIMUM_BUDGET + sum(FEES[a] for a in case.actions if a != "stop")
            if len(record["artifact_sha256"]) != 4 or record["budget"]["spent_service_credits"] != required:
                raise ValueError("Successful request is missing outputs or executed a truncated schedule")
        if any(not record[name + "_snapshot_unchanged"] for name in (
                "parameter", "auxiliary", "source", "model_execution", "observer")):
            raise ValueError("Rows retained, but execution drift invalidates the panel")
    return {"verified_requests": len(rows), "actual_media_files": sum(len(r["artifact_sha256"]) for r in rows),
            "failed_requests_retained": sum(r["failure"] is not None for r in rows),
            "exact_plan_coverage": True, "source_ids_and_targets_are_public_features": False}


def run(checkpoint_manifest, source_manifest, source_sha256, output, *, integration=False):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    manifest_path = Path(checkpoint_manifest)
    entries = {r["label"]: r for r in json.loads(manifest_path.read_text())["checkpoints"]}
    if not integration and _sha(manifest_path) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("The formal ancestor manifest must equal the four original input pins")
    ancestors = tuple((label, entries[label]["file_sha256"]) for label in (sorted(entries) if integration else dict(ANCESTORS)))
    plan = StudyPlan(ancestors, integration)
    protocol = json.loads(PROTOCOL.read_text())
    if (protocol["revision"] != 3 or protocol["primary_row_return"] != PRIMARY
            or protocol["total_episodes"] != 38400 or protocol["public_predictor"]["ridge"] != .001
            or protocol["static_schedules"] != [list(p) for p in plan.declaration()["complete_static_schedules"]]):
        raise ValueError("Execution source does not match the explicit revision-3 protocol")
    import torch
    from .model import tensor_digest
    from .runtime import TARIFF

    torch.set_num_threads(1)
    models, imports = {}, {}
    for label, _ in plan.ancestors:
        models[label], imports[label] = load_sampled_ancestor(manifest_path.parent, entries[label])
        if not integration and models[label].feature_width != 12120:
            raise ValueError("The formally qualified public layout changed")
    model_parameters = {label: tensor_digest(model.state_dict()) for label, model in models.items()}
    train_cases, static_cases = list(plan.training_branches()), list(plan.static_selection())
    output = Path(output); output.mkdir(parents=True, exist_ok=False); (output / "episodes").mkdir()
    declaration = {"schema": SCHEMA, "population": plan.declaration(), "protocol_sha256": _sha(PROTOCOL),
        "source": source, "imports": imports, "checkpoint_manifest_sha256": _sha(manifest_path),
        "ordered_TRAIN_cases_sha256": identity([c.declaration() for c in train_cases]),
        "ordered_TRAIN_STATIC_cases_sha256": identity([c.declaration() for c in static_cases]),
        "actual_invocation_meter_excludes_data_setup_and_offline_analysis": True,
        "source_cv_folds": 4, "source_cv_assignment": "source_id_mod_4_not_a_predictor_coordinate"}
    _json(output / "PLAN.json", declaration)
    all_rows, data, prefix_bindings = [], {}, {}
    try:
        train_rows, train_representatives = _collect(train_cases, models, data, output, "TRAIN", prefix_bindings=prefix_bindings)
        all_rows.extend(train_rows)
        train_features = _features(train_representatives, models, data, output, "TRAIN")
        predictors = fit_train_predictors(train_rows, train_features, plan, output / "predictors")
        static_rows, _ = _collect(static_cases, models, data, output, "TRAIN_STATIC", prefix_bindings=prefix_bindings)
        all_rows.extend(static_rows)
        global_static = select_global_static(static_rows, plan)
        frozen = {"schema": "hepta.sampled-innovation.frozen-before-CAL.v3", "source": source,
            "protocol_sha256": _sha(PROTOCOL), "predictors": predictors, "global_static": global_static,
            "TRAIN_rows_sha256": _sha(output / "TRAIN_ROWS.jsonl"),
            "TRAIN_STATIC_rows_sha256": _sha(output / "TRAIN_STATIC_ROWS.jsonl"),
            "TRAIN_public_features_sha256": _sha(output / "TRAIN_PUBLIC_FEATURES.pt"),
            "source_cv_sha256": _sha(output / "predictors/SOURCE_CV.json"),
            "CAL_data_constructed": False, "CAL_request_count_at_freeze": 0}
        _json(output / "FROZEN_BEFORE_CAL.json", frozen)
        frozen_sha = _sha(output / "FROZEN_BEFORE_CAL.json")
        verify_source(source_manifest, source_sha256)
        cal_cases = list(plan.calibration(global_static["choices"]))
        _json(output / "CAL_PLAN.json", {"frozen_before_CAL_sha256": frozen_sha,
            "actual_requests": len(cal_cases), "ordered_cases_sha256": identity([c.declaration() for c in cal_cases]),
            "joint_block_order": "source_prefix_future_interleaves_four_ancestors_x_five_branches_plus_two_global_controls"})
        cal_rows, cal_representatives = _collect(cal_cases, models, data, output, "CAL", prefix_bindings=prefix_bindings)
        all_rows.extend(cal_rows)
        cal_features = _features(cal_representatives, models, data, output, "CAL")
        if _sha(output / "FROZEN_BEFORE_CAL.json") != frozen_sha:
            raise ValueError("The public predictors or selected static plans changed after CAL admission")
        result = analyze_calibration(cal_rows, cal_features, plan, frozen, output / "predictors",
                                     bootstrap=32 if integration else 2000)
        all_cases = train_cases + static_cases + cal_cases
        verification = verify_study_outputs(output, all_cases, all_rows)
        if len(all_rows) != plan.declaration()["total_episodes"]:
            raise ValueError("Full study population was not retained")
        if {label: tensor_digest(model.state_dict()) for label, model in models.items()} != model_parameters:
            raise ValueError("Frozen generator/controller parameters changed during the study")
        verify_source(source_manifest, source_sha256)
        result.update(population=plan.declaration(), verification=verification, source=source,
                      frozen_before_CAL_sha256=frozen_sha, integration_only=integration,
                      generator_or_actor_optimization_updates=0, original_model_parameters_unchanged=True)
        _json(output / "RESULTS.json", result)
        files = {str(p.relative_to(output)): _sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
        _json(output / "ALL_FILES.json", {"schema": SCHEMA, "files": files})
        wall, cpu = time.perf_counter() - started, _cpu() - started_cpu
        service = math.fsum(row["service_cost"] for row in all_rows)
        _json(output / "FINAL_SEAL.json", {"schema": SCHEMA, "source": source,
            "all_files_sha256": _sha(output / "ALL_FILES.json"), "actual_requests": len(all_rows),
            "actual_media_files": verification["actual_media_files"], "failures": verification["failed_requests_retained"],
            "whole_process_cpu_seconds": cpu, "whole_process_wall_seconds": wall, "service_cost": service,
            "whole_process_cost": service + TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall,
            "measured_invocation_cpu_seconds": math.fsum(r["invocation_cpu_seconds"] for r in all_rows),
            "measured_invocation_wall_seconds": math.fsum(r["invocation_wall_seconds"] for r in all_rows),
            "scope": "run_entry_through_inventory; includes_data_model_setup_offline_fit_analysis_and_verification; excludes_this_final_write"})
        print(json.dumps({"status": "completed", "actual_requests": len(all_rows), "verification": verification,
                          "final_seal_sha256": _sha(output / "FINAL_SEAL.json")}), flush=True)
        return result
    except Exception as exc:
        _json(output / "ABORTED.json", {"schema": SCHEMA, "error": f"{type(exc).__name__}:{exc}",
            "completed_phase_rows": len(all_rows), "created_episode_directories": sum(p.is_dir() for p in (output / "episodes").iterdir()),
            "partial_JSONL_and_actual_files_preserved": True, "whole_process_cpu_seconds": _cpu() - started_cpu,
            "whole_process_wall_seconds": time.perf_counter() - started})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-manifest", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--integration", action="store_true")
    args = parser.parse_args()
    run(args.checkpoint_manifest, args.source_manifest, args.source_sha256, args.output, integration=args.integration)


if __name__ == "__main__":
    main()
