"""Actual fixed-prefix branch collection under a frozen sampled execution law.

The worker creates whole requests; it never forks a saved state for free or
chooses an action from a private terminal score. Prefix features are reconstructed
only after the measured request panel, using public input and its prefix stream.
All reconstruction, verification and sealing work enters whole-process cost.
"""

from dataclasses import asdict
import argparse
import hashlib
import json
import math
from pathlib import Path
import resource
import time

from .sampled_branch_dataset_v3 import (
    ANCESTORS, ANCESTOR_MANIFEST_SHA256, BranchPlan, identity,
    validate_complete_population,
)


SCHEMA = "hepta.sampled-innovation.actual-branch-worker.v3"
MEDIA = {"image": "image.png", "audio": "audio.wav", "video": "video.gif", "text": "text.txt"}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _cpu():
    now = resource.getrusage(resource.RUSAGE_SELF)
    return now.ru_utime + now.ru_stime


def _json(path, value):
    with Path(path).open("x") as file:
        json.dump(value, file, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")


def verify_source(manifest_path, expected_sha256):
    manifest_path = Path(manifest_path).resolve()
    if _sha(manifest_path) != expected_sha256:
        raise ValueError("Frozen source manifest identity changed")
    root = manifest_path.parent
    files = json.loads(manifest_path.read_text())["files"]
    if not files or not Path(__file__).resolve().is_relative_to(root):
        raise ValueError("Executing worker must belong to the declared snapshot")
    for relative, pin in files.items():
        path = root / relative
        if (Path(relative).is_absolute() or ".." in Path(relative).parts or path.is_symlink()
                or any(parent.is_symlink() for parent in path.parents if parent != root and parent.is_relative_to(root))
                or not path.resolve().is_relative_to(root) or _sha(path) != pin):
            raise ValueError("Source file changed or escaped snapshot: " + relative)
    actual = {str(p.relative_to(root)) for p in root.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and p.resolve() != manifest_path}
    if actual != set(files):
        raise ValueError("Source snapshot has undeclared or missing files")
    return {"manifest_sha256": expected_sha256, "files": len(files), "root": str(root)}


def load_sampled_ancestor(root, entry):
    """Explicit parameter transfer; this is not restoring an old execution law."""
    import torch
    from .model import tensor_digest
    from .sampled_model_v3 import SampledJointGeneratorV3

    root = Path(root).resolve(); path = root / entry["path"]
    if not path.resolve().is_relative_to(root) or _sha(path) != entry["file_sha256"]:
        raise ValueError("Ancestor file escapes its root or differs from its byte pin")
    payload = torch.load(path, map_location="cpu", weights_only=True)
    if tensor_digest(payload["model"]) != entry["model_sha256"]:
        raise ValueError("Ancestor tensor identity differs from its sidecar")
    config = payload["config"]
    if (set(config) != {"width", "depth", "mode", "boundary"}
            or config["width"] != entry["width"] or config["mode"] != entry["mode"]):
        raise ValueError("Unsupported original ancestor configuration")
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = SampledJointGeneratorV3(**config, observation="full_public")
    head_prefixes = ("actor.", "critic.", "delivery_critic.")
    current = {k: v for k, v in model.state_dict().items() if not k.startswith(head_prefixes)}
    original = {k: v for k, v in payload["model"].items() if not k.startswith(head_prefixes)}
    if set(current) != set(original) or any(current[k].shape != original[k].shape for k in current):
        raise ValueError("Generator transfer changes names or shapes")
    if any(not torch.isfinite(v).all() for v in original.values()):
        raise ValueError("Ancestor generator contains nonfinite values")
    converted = {k: v.to(dtype=current[k].dtype) for k, v in original.items()}
    missing, unexpected = model.load_state_dict(converted, strict=False)
    if unexpected or any(not name.startswith(head_prefixes) for name in missing):
        raise ValueError("Generator transfer is incomplete")
    imported = {k: v for k, v in model.state_dict().items() if k in converted}
    if tensor_digest(imported) != tensor_digest(converted):
        raise ValueError("Generator parameters changed during import")
    model.eval()
    receipt = {"schema": "hepta.sampled-innovation.ancestor-import.v3", "entry": entry,
               "original_config": config, "sampled_config": model.config,
               "original_generator_sha256": tensor_digest(original),
               "converted_generator_sha256": tensor_digest(imported),
               "transferred_names": sorted(converted), "all_generator_fields_imported": True,
               "conversion": "same_names_shapes; floating_values_converted_to_cpu_float64",
               "head_initialization_seed": 0, "heads_used_for_branch_actions": False,
               "trained_under_sampled_law": False, "old_episode_restore_claimed": False}
    return model, receipt


def reconstruct_public_prefix(model, public, case, directory):
    """No target argument; only realized prefix state is exported to predictors."""
    import torch
    from .budget_v3 import UNIT
    from .model import tensor_digest
    from .model_v3 import ControlContext

    record = json.loads((directory / "TRAJECTORY.json").read_text())
    if len(record["actions"]) < 2 or record["actions"][0]["selected_action"] != "shared":
        return None
    first = record["actions"][0]
    if "core_trace" not in first or first["after_state_sha256"] != record["actions"][1]["before_state_sha256"]:
        raise ValueError("No intact observed post-prefix decision state")
    before_model = tensor_digest(model.state_dict())
    with torch.no_grad():
        initial = model.encode(public)
        if tensor_digest(initial.tensors()) != first["before_state_sha256"]:
            raise ValueError("Public initial state does not match execution")
        rng = torch.Generator().manual_seed(case.seeds.prefix_core_seed)
        if tensor_digest(rng.get_state()) != first["core_rng_before_sha256"]:
            raise ValueError("Prefix RNG initial boundary differs")
        prefix, auxiliary = model.advance(initial, "shared", public, core_generator=rng)
        if (tensor_digest(prefix.tensors()) != first["after_state_sha256"]
                or tensor_digest(rng.get_state()) != first["core_rng_after_sha256"]
                or auxiliary["sampled_receipt"] != first["transition"]):
            raise ValueError("Prefix reconstruction differs from actual execution")
        control = ControlContext(remaining=90 * UNIT, initial=140 * UNIT, horizon=2)
        innovation = model.features(prefix, control)[0]
        original = model.features(initial, control)[0]
        input_history = innovation.clone()
        input_history[:model.ordered_width] = original[:model.ordered_width]
        # All innovation descendants must be hidden, including feedback. The
        # current shared-only prefix has no paid verify and feedback is zero.
        metadata = model.ordered_width + model.public_width
        input_history[metadata:metadata + 3] = original[metadata:metadata + 3]
    if tensor_digest(model.state_dict()) != before_model:
        raise ValueError("Read-only prefix reconstruction changed parameters")
    return {"prefix_key": list(case.prefix_key), "prefix_state_sha256": first["after_state_sha256"],
            "public_sha256": tensor_digest(public), "input_history": input_history,
            "innovation": innovation, "input_history_sha256": tensor_digest(input_history),
            "innovation_sha256": tensor_digest(innovation), "feature_width": len(innovation),
            "initial_and_realized_ordered_width": model.ordered_width,
            "public_features_width": model.public_width, "metadata_offset": metadata,
            "physical_clock_features": "logical_zero", "offline_not_deployed_query": True}


def _verify_actual_record(directory, record):
    """Verify all actual bytes and cost identities, including admitted failures."""
    from .budget_v3 import FEES, UNIT, ServiceBudget

    close = json.loads((directory / "AUDIT_CLOSE.json").read_text())
    if close["trajectory_sha256"] != _sha(directory / "TRAJECTORY.json"):
        raise ValueError("Trajectory no longer matches its audit close")
    budget = ServiceBudget(record["budget"]["initial_service_credits"])
    for event in record["events"]:
        if event["before"] != budget.receipt():
            raise ValueError("Broken actual service prefix")
        budget = budget.charge(event["action"])
        tariff = record["profile"]["physical_tariff"]
        physical = tariff["cpu_second"] * event["cpu_seconds"] + tariff["wall_second"] * event["wall_seconds"]
        if (event["after"] != budget.receipt() or event["service_credits"] != FEES[event["action"]]
                or event["service_cost"] != FEES[event["action"]] * UNIT
                or event["cpu_seconds"] < 0 or event["wall_seconds"] < 0
                or abs(event["physical_cost"] - physical) > 1e-15
                or event["amount"] != event["physical_cost"] + event["service_cost"]):
            raise ValueError("Actual cost ledger changed")
    if (budget.receipt() != record["budget"] or budget.phase != "delivered"
            or record["actual_cost"] != math.fsum(e["amount"] for e in record["events"])
            or record["net_return"] != record["observed_utility"] - record["actual_cost"]):
        raise ValueError("Actual return does not match settlement")
    tariff = record["profile"]["physical_tariff"]
    expected_net = (record["net_return"] - tariff["cpu_second"] * close["audit_close_cpu_seconds"]
                    - tariff["wall_second"] * close["audit_close_wall_seconds"])
    if (close["audit_close_cpu_seconds"] < 0 or close["audit_close_wall_seconds"] < 0
            or close["net_with_audit_close"] != expected_net):
        raise ValueError("Audit-close cost changed")
    for modality, pin in record["artifact_sha256"].items():
        if _sha(directory / "outputs" / MEDIA[modality]) != pin:
            raise ValueError("Actual media byte identity changed")
    for trace in record["core_trace_files"]:
        if trace["path"] != f"CORE-{trace['action_index']:03d}.pt" or _sha(directory / trace["path"]) != trace["sha256"]:
            raise ValueError("Actual sampled trace byte identity changed")
    return close


def run(checkpoint_manifest, source_manifest, source_sha256, output, *, role="QUALIFICATION"):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    manifest_path = Path(checkpoint_manifest)
    if _sha(manifest_path) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("The four-ancestor input manifest changed")
    entries = {r["label"]: r for r in json.loads(manifest_path.read_text())["checkpoints"]}
    if {name: entry["file_sha256"] for name, entry in entries.items()} != dict(ANCESTORS):
        raise ValueError("The ancestor population differs from the frozen design")
    # Formal TRAIN/CAL additionally need the qualification and frozen predictor
    # admission implemented in a later source. This first worker cannot bypass it.
    if role != "QUALIFICATION":
        raise ValueError("This source admits only the independent 160-request qualification")
    import torch
    from .model import tensor_digest
    from .mechanism_data import batch
    from .runtime import TARIFF
    from .sampled_execution_contract_v3 import RestorationObserver
    from .sampled_random_streams_v3 import SampledSeedPlan
    from .sampled_runtime_v3 import execute_sampled

    torch.set_num_threads(1)
    models, imports = {}, {}
    for label, entry in entries.items():
        models[label], imports[label] = load_sampled_ancestor(manifest_path.parent, entry)
    plan = BranchPlan(True); cases = list(plan.cases(role)); cases_by_id = {c.case_id: c for c in cases}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    _json(output / "PLAN.json", {"schema": SCHEMA, "declaration": plan.declaration(), "source": source,
          "checkpoint_manifest_sha256": ANCESTOR_MANIFEST_SHA256, "role": role,
          "cases_sha256": identity([asdict(c) for c in cases]), "imports": imports})
    (output / "episodes").mkdir()
    rows, representatives, data = [], {}, {}
    try:
        with (output / "ROWS.jsonl").open("x") as stream:
            for index, case in enumerate(cases):
                if case.source_id not in data:
                    public, target = batch([case.source_id], case.source_namespace)
                    public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
                    data[case.source_id] = (public, RestorationObserver(target, namespace=case.source_namespace,
                                                                       source_id=case.source_id))
                public, observer = data[case.source_id]
                directory = output / "episodes" / case.case_id
                with torch.no_grad():
                    episode = execute_sampled(models[case.ancestor], public, observer, directory,
                        seed=case.seeds.policy_seed, source_id=case.source_id, initial_credits=case.initial_credits,
                        horizon=case.horizon, strategy="fixed", fixed_actions=case.actions,
                        sampled_seed_plan=SampledSeedPlan(**asdict(case.seeds)), resource_observation="logical_zero")
                record = episode.record
                state = record["actions"][1]["before_state_sha256"] if len(record["actions"]) >= 2 else None
                row = {"case_id": case.case_id, "case": asdict(case), "seed_plan": record["sampled_seed_plan"],
                    "requested_actions": list(case.actions), "resource_observation": record["profile"]["resource_observation"],
                    "trajectory_sha256": _sha(directory / "TRAJECTORY.json"),
                    "runtime_profile_sha256": record["profile_sha256"],
                    "model_execution_sha256": record["model_execution_snapshot_sha256"],
                    "public_sha256": record["input_sha256"], "prefix_state_sha256": state,
                    "artifact_sha256": record["artifact_sha256"], "failure": record["failure"],
                    "observed_utility": record["observed_utility"], "actual_cost": record["actual_cost"],
                    "service_cost": record["service_cost"],
                    "service_only_return": record["service_only_return"], "net_return": record["net_return"],
                    "net_with_audit_close": record["net_with_audit_close"]}
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"); stream.flush(); rows.append(row)
                if state is not None:
                    representatives.setdefault(case.prefix_key, case)
                if (index + 1) % 40 == 0:
                    print(json.dumps({"completed": index + 1, "planned": len(cases)}), flush=True)
        coverage = validate_complete_population(plan, role, rows)
        features = []
        for case in representatives.values():
            features.append(reconstruct_public_prefix(models[case.ancestor], data[case.source_id][0], case,
                                                       output / "episodes" / case.case_id))
        torch.save({"schema": "hepta.sampled-innovation.public-prefix-features.v3", "rows": features},
                   output / "PUBLIC_PREFIX_FEATURES.pt")
        reopened = torch.load(output / "PUBLIC_PREFIX_FEATURES.pt", weights_only=True, map_location="cpu")
        if tensor_digest(reopened["rows"]) != tensor_digest(features):
            raise ValueError("Public feature archive changed on write/readback")
        for row in rows:
            directory = output / "episodes" / row["case_id"]
            if _sha(directory / "TRAJECTORY.json") != row["trajectory_sha256"]:
                raise ValueError("Row no longer binds its actual trajectory")
            record = json.loads((directory / "TRAJECTORY.json").read_text())
            _verify_actual_record(directory, record)
            case = cases_by_id[row["case_id"]]
            if record["failure"] is None and record["budget"]["spent_service_credits"] != case.required_service_credits:
                raise ValueError("Successful branch did not execute its complete planned service path")
            if any(not record[name + "_snapshot_unchanged"] for name in (
                    "parameter", "auxiliary", "source", "model_execution", "observer")):
                raise ValueError("Admitted rows preserved, but execution drift invalidates qualification")
        verify_source(source_manifest, source_sha256)
        state_counts = {label: len({r["prefix_state_sha256"] for r in rows if r["case"]["ancestor"] == label
                                   and r["prefix_state_sha256"] is not None}) for label, _ in ANCESTORS}
        source_groups = {}
        for feature in features:
            key = (feature["prefix_key"][3], feature["prefix_key"][2])
            source_groups.setdefault(key, []).append(feature)
        variation = []
        for (ancestor, source_id), group in sorted(source_groups.items()):
            history_count = len({f["input_history_sha256"] for f in group})
            if history_count != 1:
                raise ValueError("Input/history view leaked a prefix-draw-dependent value")
            variation.append({"ancestor": ancestor, "source_id": source_id,
                "input_history_feature_count": history_count,
                "realized_prefix_state_count": len({f["prefix_state_sha256"] for f in group}),
                "innovation_feature_count": len({f["innovation_sha256"] for f in group})})
        _json(output / "PREFIX_VARIATION.json", {"groups": variation,
              "nonzero_variation_is_not_proof_of_predictive_or_control_value": True})
        result = {"schema": SCHEMA, "status": "completed", "coverage": coverage,
            "actual_media_and_cost_ledger_verified": True, "actual_requests": len(rows),
            "actual_media_files": sum(len(r["artifact_sha256"]) for r in rows),
            "failures": sum(r["failure"] is not None for r in rows), "prefix_state_counts_by_ancestor": state_counts,
            "feature_archive_sha256": _sha(output / "PUBLIC_PREFIX_FEATURES.pt"),
            "public_feature_widths": sorted({r["feature_width"] for r in features}),
            "source": source, "qualification_only": True, "semantic_qualification": False}
        _json(output / "RESULTS.json", result)
        files = {str(p.relative_to(output)): _sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
        _json(output / "ALL_FILES.json", {"schema": "hepta.sampled-innovation.file-inventory.v3", "files": files})
        wall, cpu = time.perf_counter() - started, _cpu() - started_cpu
        service = math.fsum(r["service_cost"] for r in rows)
        _json(output / "FINAL_SEAL.json", {"schema": SCHEMA, "all_files_sha256": _sha(output / "ALL_FILES.json"),
              "whole_process_cpu_seconds": cpu, "whole_process_wall_seconds": wall,
              "service_cost": service, "whole_process_cost": service + TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall,
              "meter_scope": "run_entry_including_lazy_Torch_import_through_all_files_inventory; excludes_final_receipt_write",
              "measured_episode_total_is_not_whole_process_total": True})
        print(json.dumps(result, sort_keys=True), flush=True)
        return result
    except Exception as exc:
        _json(output / "ABORTED.json", {"schema": SCHEMA, "status": "aborted_preserve_all_files",
              "error": f"{type(exc).__name__}:{exc}", "retained_rows": len(rows),
              "created_episode_directories": sum(p.is_dir() for p in (output / "episodes").iterdir()),
              "whole_process_cpu_seconds": _cpu() - started_cpu,
              "whole_process_wall_seconds": time.perf_counter() - started})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-manifest", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.checkpoint_manifest, args.source_manifest, args.source_sha256, args.output)


if __name__ == "__main__":
    main()
