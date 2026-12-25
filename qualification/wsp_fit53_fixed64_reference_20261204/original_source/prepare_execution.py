"""Freeze fixed reader, sources, limits and invocation after staging; no entropy."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path

from execution_validation import PROFILE, validate
from sample_once import encoded, pins_at, sha, synced_new, sync_directory

ROOT = Path(__file__).resolve().parent
READER_ROOT = Path("/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1")


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    seal_raw, seal, inputs = pins_at(ROOT)
    assert os.name == "posix" and os.uname().sysname == "Linux"
    memory_available = next(int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
                            if line.startswith("MemAvailable:"))
    assert memory_available >= 2*1024**3
    cpu = min(os.sched_getaffinity(0))
    artifacts = ROOT/"artifacts"
    locations = {name: str(artifacts/name) for name in inputs["artifacts"]}
    for name, expected in inputs["artifacts"].items():
        got = pin(Path(locations[name]))
        assert got["bytes"] == expected["bytes"] and got["sha256"] == expected["sha256"]
    invocation = {
        "schema": "hepta-fit53-new-schedule-fixed-invocation-v1",
        "model_order": inputs["model_order"],
        "batches": [{"domain": d, "ordinals": [i, i+1]} for d in ("iid", "ood") for i in range(0, 32, 2)],
        "native_calls": 256, "retry_failed_calls": False, "skip_quality_rejections": False,
        "independent_full_graph_check_each_world": True,
        "native_binary_schedules_per_call": 2, "native_mathematics_seconds_per_call": 30,
        "source_packet_features_are_separate": True,
        "schema_defined_by": "qualified reader/src/main.rs with deny_unknown_fields",
    }
    synced_new(ROOT/"INVOCATION_CONTRACT.json", encoded(invocation)+b"\n")
    evidence = ROOT/"qualified_support"
    execution_artifacts = {
        "reader_binary": pin(READER_ROOT/"target/release/fit53-fixed-reference-native-reader"),
        "reader_source_manifest": pin(evidence/"COMPILED_SOURCE_MANIFEST_V1.json"),
        "reader_qualification": pin(evidence/"INDEPENDENT_READBACK_V1.json"),
        "reader_build_receipt": pin(evidence/"BUILD_V1.json"),
        "reader_actual_receipt": pin(evidence/"ACTUAL_RESULT_V1.json"),
        "reader_identity": pin(evidence/"IMPLEMENTATION_IDENTITY_V1.json"),
        "runner_source": pin(ROOT/"evaluate_once.py"),
        "invocation_contract": pin(ROOT/"INVOCATION_CONTRACT.json"),
        "reference_readback_source": pin(evidence/"reference_readback.py"),
        "decimal_source": pin(evidence/"normalized_readback_original.py"),
        "charge_bound_source": pin(evidence/"charge_bound.py"),
        "charge_bound_certificate": pin(evidence/"CHARGE_BOUND_V1.json"),
    }
    freeze = {
        "schema": "hepta-fit53-fixed-reference-execution-freeze-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "design_seal_sha256": sha(seal_raw), "reference_reader_qualified": True,
        "source_fee_range_bound_verified_before_sampling": True,
        "environment_profile": "independent-normalized-ctmc-with-train-fitted-decoder-reference",
        "native_profile": PROFILE, "candidate_selection_allowed": False, "new_fits_allowed": False,
        "output_directory": str(ROOT/"draw_once"), "artifact_locations": locations,
        "reader_source_root": str(READER_ROOT), "execution_artifacts": execution_artifacts,
        "cpu_affinity": cpu, "memory_available_at_freeze": memory_available,
        "limits": {"worlds_per_domain": 32, "max_states_per_world": 20000,
                   "memory_bytes": 1024**3, "wall_seconds": 900, "cpu_seconds": 600,
                   "per_child_cpu_seconds": 35, "per_child_wall_seconds": 40,
                   "maximum_raw_response_bytes": 8*1024**2+1, "maximum_request_bytes": 4*1024**2,
                   "maximum_evidence_bytes": 3*1024**3, "max_native_calls": 256, "models_per_pair": 8},
        "new_entropy_requests": 0, "new_schedules_drawn": 0, "new_model_forwards": 0,
        "live_runtime_owner_or_pointer_modified": False,
        "reader_qualification_does_not_claim_new_world_model_efficacy": True,
        "provider_fallback": "Kaggle same-key resume HTTP403; Colab allocation_unknown retained; no new submission",
    }
    raw = encoded(freeze)+b"\n"
    path = ROOT/"EXECUTION_FREEZE.json"
    synced_new(path, raw)
    validate(ROOT, path, sha(raw))
    sync_directory(ROOT)
    print(json.dumps({"status": "EXECUTION_FROZEN_NO_DRAW", "execution_freeze": pin(path),
                      "design_seal_sha256": sha(seal_raw), "new_entropy_requests": 0,
                      "new_model_forwards": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
