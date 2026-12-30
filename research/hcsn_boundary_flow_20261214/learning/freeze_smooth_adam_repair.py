"""Freeze an explicitly post-failure BP repair before any new learning run.

No teacher/student integration occurs here. The original train inputs remain
byte-identical as JSON values; new heldout inputs are generated from three
unused seeds. Optimizer rules are inherited, with only early stopping removed.
"""
import base64
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from freeze_smooth_identification import panel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIOR_RESULT_SHA = "a9fac02ff8aa8cbc41f0123072e95b8b51367bc0b64274341b7195fff751b83e"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    protocol_path = HERE / "smooth_adam_repair_protocol_v1.json"
    payload_path = HERE / "smooth_adam_repair_payload_v1.py"
    manifest_path = HERE / "smooth_adam_repair_payload_manifest_v1.json"
    if any(path.exists() for path in (protocol_path, payload_path, manifest_path)):
        raise FileExistsError("repair freeze outputs already exist")
    prior_path = ROOT / "results/smooth_identification.cpu.v1.json"
    if sha(prior_path) != PRIOR_RESULT_SHA:
        raise ValueError("immutable prior failure identity")
    prior = json.loads(prior_path.read_text())
    original_path = HERE / "smooth_identification_protocol_v1.json"
    original = json.loads(original_path.read_text())
    table = json.loads((ROOT / "reference/liquidity_field_table_v1.json").read_text())
    seeds = [2026121468, 2026121469, 2026121470]
    pieces = [panel(seed, (17., 29.), table) for seed in seeds]
    heldout = {"seeds": seeds,
               "physical_initial_state": np.concatenate([piece["physical_initial_state"] for piece in pieces], axis=0).tolist(),
               "drive_by_step": np.concatenate([piece["drive_by_step"] for piece in pieces], axis=1).tolist(),
               "message_noise": np.concatenate([piece["message_noise"] for piece in pieces], axis=0).tolist(),
               "input_periods_in_steps": [17., 29.], "initial_a_anchor_amplitude": .0004,
               "message_noise_scope": pieces[0]["message_noise_scope"],
               "scope": "Twelve new initial/input trajectories, three seed groups of four with the same known noise patterns; not three new teacher/model learning tasks."}
    source_names = list(original["source_sha256"]) + ["learning/run_smooth_adam_repair.py", "learning/freeze_smooth_adam_repair.py"]
    protocol = {name: original[name] for name in (
        "graph", "teacher_theta", "student_initial_theta", "parameter_names", "parameter_map",
        "parameter_lower", "parameter_upper", "dtype", "device", "threads", "dt", "steps", "observed_steps",
        "channel_scales", "physical_coordinate_contract", "backend_contract", "target_contract",
        "common_train_gate", "heldout_gate", "adjoint_adam", "initial_gradient_check")}
    protocol.update({
        "schema": "hcsn-smooth-adam-fixed-budget-repair-protocol-v1",
        "task": "post_failure_fixed128_bp_new_heldout_confirmation",
        "frozen_before_repair_learning_execution": True,
        "designed_after_observing_previous_heldout_failure": True,
        "prior_failed_result_sha256": PRIOR_RESULT_SHA,
        "prior_protocol_sha256": sha(original_path),
        "source_sha256": {name: sha(ROOT / name) for name in source_names},
        "unchanged_train_teacher_sha256": prior["runs"][0]["teacher_observation_sha256"]["train"],
        "panels": {"train": original["panels"]["train"], "heldout": heldout},
        "selected_update": 128,
        "selection_policy": "Reset to the original student and run exactly128 Adam updates using the original schedule; select the final update only. A training threshold crossing is logged but never stops training or selects a checkpoint. Budget/exception failure stays partial. No candidate-count or parameter tuning based on the new heldout.",
        "repair_rationale": "The original train-gate stop at update6 passed train/relative heldout gates but failed only heldout absolute MSE. This deliberately removes that early-stop rule without changing the teacher, train inputs, parameter map, Adam hyperparameters or final-quality thresholds. It is a post-failure repair, not a replacement of the original prospective result.",
        "heldout_policy": "Generate all new twelve heldout teacher observations and compute only initial/final heldout losses after the fixed-budget training ends. Never evaluate the old failed heldout in this new run. Three seed-group diagnostics are descriptive and do not add a selection or quality gate; pooled twelve-trajectory gates are fixed here.",
        "training_window_seconds": 210., "complete_method_budget_seconds": 240.,
        "whole_training_window_seconds": 500., "whole_payload_budget_seconds": 540.,
        "official_job_limit_seconds": 600, "official_cpu_cores": 1, "official_memory_gib": 2,
        "timing_contract": "Include fresh flow preparation, original train teacher regeneration, initial forward/reverse check, every one of the128 reverse-mode Adam updates and all projections/checks, final common sensitivity diagnostic, and new heldout teacher/initial/final/group metrics. Common imports/source validation/full finite-difference preflight reported separately and within payload total. No timing ratio with the earlier differently stopped Box-GN or old failed Adam; no optimizer ranking.",
        "claim_policy": "Failure-informed four-state BP repair with a new heldout panel. The original6-update failure remains unchanged and explicitly reported. A pass establishes finite learning and new-trajectory prediction for one same-model full-state toy identification problem. It does not establish unique parameter recovery, real-data multimodal learning, a foundation model, general training advantage, or robustness across teachers."
    })
    if protocol["panels"]["train"] != original["panels"]["train"]:
        raise ValueError("original train inputs changed")
    with protocol_path.open("x") as stream:
        stream.write(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    files = {}
    for name in source_names + ["learning/" + protocol_path.name]:
        raw = (ROOT / name).read_bytes()
        files[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "base64": base64.b64encode(raw).decode()}
    manifest = {"schema": "hcsn-smooth-adam-repair-payload-manifest-v1",
                "files_sha256": {name: entry["sha256"] for name, entry in files.items()},
                "protocol_sha256": sha(protocol_path), "builder_sha256": sha(__file__)}
    encoded = base64.b64encode(zlib.compress(json.dumps({"manifest": manifest, "files": files},
                                                       sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    script = '''"""Frozen post-failure fixed128 BP repair; no intermediate heldout evaluation."""
import time
started = time.perf_counter()
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[name] = "1"
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys
import zlib
sys.dont_write_bytecode = True
DATA = """PAYLOAD_DATA"""
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd() / "hcsn_smooth_adam_repair_v1"
root.mkdir(exist_ok=False)
inputs = root / "inputs"
inputs.mkdir()
for relative, entry in archive["files"].items():
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("relative frozen source paths required")
    raw = base64.b64decode(entry["base64"])
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("frozen source identity mismatch")
    path = inputs / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
manifest = root / "payload_manifest.json"
with manifest.open("x") as stream:
    stream.write(json.dumps(archive["manifest"], indent=2) + "\\n")
sys.path.insert(0, str(inputs / "learning"))
sys.path.insert(0, str(inputs))
runner = runpy.run_path(str(inputs / "learning/run_smooth_adam_repair.py"), run_name="hcsn_smooth_adam_repair_runner")
arguments = ["--protocol", str(inputs / "learning/smooth_adam_repair_protocol_v1.json"),
             "--manifest", str(manifest), "--output", str(root / "smooth_adam_repair.cpu.v1.json"),
             "--progress", str(root / "smooth_adam_repair.cpu.v1.progress.jsonl")]
exit_code = 0
try:
    runner["main"](arguments, payload_started=started)
except SystemExit as error:
    exit_code = int(error.code or 0)
finally:
    receipt = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "protocol_sha256": archive["manifest"]["protocol_sha256"],
               "payload_seconds": time.perf_counter() - started, "runner_exit_code": exit_code,
               "outputs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in root.iterdir() if p.is_file()}}
    with (root / "payload_completed.json").open("x") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\\n")
    print(json.dumps({"completed": True, **receipt}), flush=True)
if exit_code:
    raise SystemExit(exit_code)
'''.replace("PAYLOAD_DATA", encoded)
    compile(script, str(payload_path), "exec")
    with payload_path.open("x") as stream:
        stream.write(script)
    with manifest_path.open("x") as stream:
        stream.write(json.dumps(manifest, indent=2) + "\n")
    sorted_manifest = json.loads(json.dumps(manifest, sort_keys=True))
    runtime_manifest_sha = hashlib.sha256((json.dumps(sorted_manifest, indent=2) + "\n").encode()).hexdigest()
    print(json.dumps({"protocol_sha256": sha(protocol_path), "source_manifest_sha256": sha(manifest_path),
                      "runtime_manifest_sha256": runtime_manifest_sha,
                      "payload_sha256": sha(payload_path), "payload_bytes": payload_path.stat().st_size,
                      "teacher_or_student_integrated": False, "learning_updates_executed": False}))


if __name__ == "__main__":
    main()
