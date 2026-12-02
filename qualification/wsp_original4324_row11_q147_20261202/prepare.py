"""Bind the next fixed row11/Q147 design to completed source/runtime and caches."""
from pathlib import Path
import copy
import hashlib
import json
import os
import sys


def main():
    root, previous, research_base = map(Path, sys.argv[1:4])
    raw = (previous / "PROTOCOL.json").read_bytes()
    assert len(raw) == 10332 and hashlib.sha256(raw).hexdigest() == "3c2e1a7a95bae577abb7cde7b70b19bfbb9b88ba25bd32d6775dc803bb1ccab9"
    old = json.loads(raw)
    design = json.loads((root / "PROTOCOL.design.json").read_bytes())
    assert design["input"]["states"] == 59256 and design["family"]["row"] == 11
    assert design["family"]["Q_coefficient_abs_cap"] == 8
    assert design["input"]["input_snapshot_sha256"] == old["input_snapshot_sha256"]
    reused = {}
    for key, pin in design["reuse"].items():
        path = research_base / pin["relative_path"]
        value = path.read_bytes()
        assert len(value) == pin["bytes"] and hashlib.sha256(value).hexdigest() == pin["sha256"]
        reused[key] = dict(pin, path=str(path))
    protocol = {key: copy.deepcopy(old[key]) for key in ("trace", "runtime_source_commit", "runtime_source_tree",
        "input_snapshot_path", "input_snapshot_sha256", "runtime", "python_environment", "source_qualification",
        "solver_environment_source")}
    protocol.update({"schema": "hepta.original4324.row11-q147.execution.v1",
        "status": "SOURCE_RUNTIME_AND_CACHED_FEATURES_BOUND_SINGLE_PROPOSAL",
        "accepted_design_commit": "e414a14dc89147daf3d8597274a8b5145deb64df", "design": design,
        "solver": design["solver"], "reuse": reused,
        "budgets": {"planning_cpu_seconds": 180, "planning_wall_seconds": 360,
                    "full_qualification_cpu_seconds": 300, "full_qualification_wall_seconds": 300},
        "qualifier_gates": {"minimum_gross_gain": 2**-20, "declared_edit_cost": 0},
        "no_failure_retry": True, "production_adoption": False,
        "private_call_authorization": "Root-directed authorized isolated research: one fixed row11/Q147 proposal and conditional complete cohort/owner; no online model or new world.",
        "parent_protocol": {"path": str(previous / "PROTOCOL.json"), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}})
    destination = root / "PROTOCOL.json"
    with destination.open("x") as handle:
        json.dump(protocol, handle, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"protocol_bytes": destination.stat().st_size,
        "protocol_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(), "solver_calls": 0, "model_calls": 0}))


if __name__ == "__main__":
    main()
