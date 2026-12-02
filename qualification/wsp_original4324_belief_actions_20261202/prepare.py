"""Bind the accepted design to already qualified input/runtime receipts; no solve."""
from pathlib import Path
import copy
import hashlib
import json
import sys


def main():
    root, previous, solver_root = map(Path,sys.argv[1:4])
    raw = (previous / "PROTOCOL.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "1937267507b11ba4e5f307f0e4958c3cb32705a43087b4a5e802428756e7efb8"
    old = json.loads(raw)
    design = json.loads((root / "PROTOCOL.design.json").read_bytes())
    assert design["input"]["states"] == 59256 and design["family"]["coefficient_abs_cap"] == 8
    assert design["input"]["input_snapshot_sha256"] == old["input_snapshot_sha256"]
    solver_raw = (solver_root / "PROTOCOL.json").read_bytes()
    assert hashlib.sha256(solver_raw).hexdigest() == design["runtime"]["scipy_source_protocol_sha256"]
    protocol = {k:copy.deepcopy(old[k]) for k in ("trace","runtime_source_commit","runtime_source_tree",
        "input_snapshot_path","input_snapshot_sha256","runtime","python_environment","source_qualification")}
    protocol.update({"schema":"hepta.original4324.belief-actions.execution.v1",
        "status":"SOURCE_AND_RUNTIME_BOUND_SINGLE_LP_PROTOCOL",
        "accepted_design_commit":"ef75dc1694be42dedfcbe3d63efeca65bb08dbb4",
        "design":design,"solver":design["solver"],
        "solver_environment_source":{"path":str(solver_root / "PROTOCOL.json"),"bytes":len(solver_raw),
            "sha256":hashlib.sha256(solver_raw).hexdigest()},
        "budgets":{"planning_cpu_seconds":180,"planning_wall_seconds":360,
            "full_qualification_cpu_seconds":300,"full_qualification_wall_seconds":300},
        "qualifier_gates":{"minimum_gross_gain":2**-20,"declared_edit_cost":0},
        "no_failure_retry":True,"production_adoption":False,
        "private_call_authorization":"Previously authorized frozen B49 action-map family, one LP and conditional full native cohort/owner; no new worlds or online model.",
        "parent_protocol":{"path":str(previous / "PROTOCOL.json"),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}})
    destination = root / "PROTOCOL.json"
    with destination.open("x") as handle:
        json.dump(protocol,handle,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        import os
        os.fsync(handle.fileno())
    print(json.dumps({"protocol_bytes":destination.stat().st_size,
        "protocol_sha256":hashlib.sha256(destination.read_bytes()).hexdigest(),
        "solver_calls":0,"model_calls":0}))


if __name__ == "__main__":
    main()
