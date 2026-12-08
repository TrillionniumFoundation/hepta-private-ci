"""Complete source blocks for the unchanged 38,400-request headroom study.

Each block retains all ancestors, prefix/future draws and candidates of its
sources. Splitting is by independent planned work, never by truncating an
oversized artifact or dropping failed requests. CAL requires a prior TRAIN seal.
"""

import argparse
import json
import math
from pathlib import Path
import time

from .sampled_branch_dataset_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256, identity
from .sampled_branch_headroom_v3 import PROTOCOL, _collect, _features, verify_study_outputs
from .sampled_branch_study_v3 import StudyPlan
from .sampled_branch_worker_v3 import _cpu, _json, _sha, load_sampled_ancestor, verify_source


SCHEMA = "hepta.sampled-innovation.complete-source-block.v3"
QUALIFICATION_SCHEMA = "hepta.sampled-headroom.partition-qualification.v3"
EXPECTED_TESTS = 15
PHASES = ("TRAIN", "TRAIN_STATIC", "CAL")


def partitions(plan):
    width = 2 if plan.integration else 4
    return [{"phase": phase, "index": index, "source_start": start,
             "source_stop": min(start + width, plan.sizes[phase])}
            for phase in PHASES for index, start in enumerate(range(0, plan.sizes[phase], width))]


def block_cases(plan, phase, index, static_choices=None):
    if type(index) is not int:
        raise ValueError("A canonical integer source-block index is required")
    block = next((item for item in partitions(plan) if item["phase"] == phase and item["index"] == index), None)
    if block is None:
        raise ValueError("Source block is not in the complete frozen population")
    if phase == "CAL":
        cases = plan.calibration(static_choices)
    else:
        if static_choices is not None:
            raise ValueError("TRAIN collection cannot consume CAL choices")
        cases = plan.training_branches() if phase == "TRAIN" else plan.static_selection()
    result = [case for case in cases if block["source_start"] <= case.source_id < block["source_stop"]]
    if not result:
        raise ValueError("An empty source block cannot replace scientific work")
    return block, result


def qualification_receipt(path, pin, source_sha):
    path = Path(path)
    if _sha(path) != pin:
        raise ValueError("Cloud qualification receipt byte identity changed")
    receipt = json.loads(path.read_text())
    if (receipt.get("schema") != QUALIFICATION_SCHEMA or receipt.get("source_manifest_sha256") != source_sha
            or receipt.get("protocol_sha256") != _sha(PROTOCOL) or receipt.get("ran") != EXPECTED_TESTS
            or receipt.get("success") is not True or receipt.get("formal_TRAIN_CAL_accessed") is not False
            or any(receipt.get(key) != 0 for key in ("failures", "errors", "skipped"))):
        raise ValueError("Formal blocks require all same-source cloud qualification tests")
    return receipt


def read_frozen(path, pin, source_sha, plan):
    path = Path(path)
    if _sha(path) != pin:
        raise ValueError("Pre-CAL TRAIN seal byte identity changed")
    frozen = json.loads(path.read_text())
    if (frozen.get("schema") != "hepta.sampled-innovation.partitioned-frozen-before-CAL.v3"
            or frozen.get("source_manifest_sha256") != source_sha or frozen.get("protocol_sha256") != _sha(PROTOCOL)
            or frozen.get("population_identity") != identity(plan.declaration())
            or frozen.get("CAL_request_count_at_freeze") != 0 or frozen.get("CAL_data_constructed") is not False
            or frozen.get("TRAIN_requests") != plan.declaration()["episodes"]["TRAIN_BRANCH"]
            or frozen.get("TRAIN_STATIC_requests") != plan.declaration()["episodes"]["TRAIN_STATIC"]):
        raise ValueError("CAL admission does not bind the complete unchanged TRAIN population")
    # Validation of every choice is performed before a CAL source is constructed.
    next(iter(plan.calibration(frozen["global_static"]["choices"])))
    return frozen


def collect_block(checkpoint_manifest, source_manifest, source_sha256, output, *, phase, index,
                  frozen_path=None, frozen_sha256=None, qualification_path=None,
                  qualification_sha256=None, integration=False):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    manifest = Path(checkpoint_manifest)
    entries = {item["label"]: item for item in json.loads(manifest.read_text())["checkpoints"]}
    if not integration and _sha(manifest) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("The four original ancestor input pins changed")
    names = sorted(entries) if integration else dict(ANCESTORS)
    plan = StudyPlan(tuple((name, entries[name]["file_sha256"]) for name in names), integration)
    if not integration:
        qualification_receipt(qualification_path, qualification_sha256, source_sha256)
    frozen = read_frozen(frozen_path, frozen_sha256, source_sha256, plan) if phase == "CAL" else None
    if phase != "CAL" and (frozen_path is not None or frozen_sha256 is not None):
        raise ValueError("TRAIN blocks cannot read post-TRAIN admission")
    block, cases = block_cases(plan, phase, index, None if frozen is None else frozen["global_static"]["choices"])
    import torch
    from .model import tensor_digest
    from .runtime import TARIFF

    torch.set_num_threads(1)
    models, imports = {}, {}
    for name, _ in plan.ancestors:
        models[name], imports[name] = load_sampled_ancestor(manifest.parent, entries[name])
        if not integration and models[name].feature_width != 12120:
            raise ValueError("The canonical public feature layout changed")
    before = {name: tensor_digest(model.state_dict()) for name, model in models.items()}
    output = Path(output); output.mkdir(parents=True, exist_ok=False); (output / "episodes").mkdir()
    _json(output / "PLAN.json", {"schema": SCHEMA, "block": block, "population": plan.declaration(),
        "source_manifest_sha256": source_sha256, "source": source, "protocol_sha256": _sha(PROTOCOL),
        "checkpoint_manifest_sha256": _sha(manifest), "imports": imports,
        "ordered_cases_sha256": identity([case.declaration() for case in cases]), "actual_requests": len(cases),
        "qualification_sha256": qualification_sha256, "frozen_before_CAL_sha256": frozen_sha256,
        "all_ancestors_and_candidates_of_each_source_retained": True, "integration_only": integration})
    try:
        rows, representatives = _collect(cases, models, data := {}, output, phase, prefix_bindings={})
        features = _features(representatives, models, data, output, phase) if phase != "TRAIN_STATIC" else {}
        verification = verify_study_outputs(output, cases, rows)
        if before != {name: tensor_digest(model.state_dict()) for name, model in models.items()}:
            raise ValueError("Frozen ancestor parameters changed during collection")
        verify_source(source_manifest, source_sha256)
        if frozen is not None:
            read_frozen(frozen_path, frozen_sha256, source_sha256, plan)
        _json(output / "RESULTS.json", {"schema": SCHEMA, "block": block, "verification": verification,
            "source_manifest_sha256": source_sha256, "public_prefix_rows": len(features),
            "predictor_fitting_or_query_performed": False, "generator_or_actor_updates": 0,
            "whole_population_preserved": True, "integration_only": integration})
        files = {str(path.relative_to(output)): _sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
        _json(output / "ALL_FILES.json", {"schema": SCHEMA, "files": files})
        cpu, wall = _cpu() - started_cpu, time.perf_counter() - started
        service = math.fsum(row["service_cost"] for row in rows)
        seal = {"schema": SCHEMA, "block": block, "source_manifest_sha256": source_sha256,
            "all_files_sha256": _sha(output / "ALL_FILES.json"), "actual_requests": len(rows),
            "actual_media_files": verification["actual_media_files"], "failed_requests_retained": verification["failed_requests_retained"],
            "whole_process_cpu_seconds": cpu, "whole_process_wall_seconds": wall,
            "whole_process_cost": service + TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall,
            "service_cost": service, "integration_only": integration,
            "meter_scope": "collector_entry_through_inventory;_outer_startup_transport_archive_separately_recorded"}
        _json(output / "FINAL_SEAL.json", seal)
        print(json.dumps({"completed_block": block, "actual_requests": len(rows),
                          "final_seal_sha256": _sha(output / "FINAL_SEAL.json")}), flush=True)
        return seal
    except BaseException as exc:
        _json(output / "ABORTED.json", {"schema": SCHEMA, "block": block, "error": f"{type(exc).__name__}:{exc}",
            "partial_files_and_failed_requests_preserved": True,
            "created_episode_directories": sum(path.is_dir() for path in (output / "episodes").iterdir()),
            "whole_process_cpu_seconds": _cpu() - started_cpu, "whole_process_wall_seconds": time.perf_counter() - started})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-manifest", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", choices=PHASES, required=True)
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--frozen", type=Path)
    parser.add_argument("--frozen-sha256")
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--qualification-sha256", required=True)
    args = parser.parse_args()
    collect_block(args.checkpoint_manifest, args.source_manifest, args.source_sha256, args.output,
                  phase=args.phase, index=args.index, frozen_path=args.frozen,
                  frozen_sha256=args.frozen_sha256, qualification_path=args.qualification,
                  qualification_sha256=args.qualification_sha256)


if __name__ == "__main__":
    main()
