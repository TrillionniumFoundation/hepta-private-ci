"""Freeze the event-time learning source/protocol without running a model."""

import base64
import hashlib
import json
from pathlib import Path
import zlib


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    protocol_path = ROOT/"learning/event_time_protocol_v1.json"
    payload_path = ROOT/"learning/event_time_payload_v1.py"
    manifest_path = ROOT/"learning/event_time_payload_manifest_v1.json"
    if any(path.exists() for path in (protocol_path, payload_path, manifest_path)):
        raise FileExistsError("event freeze outputs already exist")
    names = ["smooth_receiver.py", "causal_network.py", "confinement.py",
             "reference/liquidity_field.py", "reference/liquidity_field_table_v1.json",
             "learning/event_time_learning.py", "learning/event_time_probe.py",
             "learning/make_event_time_payload.py"]
    for name in names:
        if name.endswith(".py"):
            compile((ROOT/name).read_text(), name, "exec")
    protocol = {
        "schema": "hcsn-first-event-discrete-adjoint-learning-protocol-v1",
        "frozen_before_any_teacher_or_student_rollout": True,
        "source_sha256": {name: sha(ROOT/name) for name in names},
        "graph": [[1.]], "message_noise": 0.,
        "fixed_parameters": {"eta": .7, "amplitude": .0004, "ratio": 2.},
        "teacher_gain": .18, "initial_gain": .05,
        "initial_state_policy": {
            "margin": .05, "z": .1, "w": .1,
            "recovery": "h=1.62*R(.05,.1,e), from the retained financial table",
            "physical": "Generate a=.05+b(.1,e),h,z,w once at runtime without using teacher gain; hold that physical state fixed for every candidate."},
        "training_drives": [-.035, -.045], "heldout_drives": [-.04, -.05],
        "dt": 1/128, "maximum_steps": 512,
        "minimum_downward_speed": 1e-4, "minimum_endpoint_fraction": 1e-9,
        "event_contract": "First actual discrete pair x_n>0>=x_(n+1); t=n*dt+dt*x_n/(x_n-x_(n+1)). Require negative segment and actual left/interpolated/right RHS speeds, and a strictly interior endpoint fraction. Do not skip an unqualified first crossing to choose a later one.",
        "gradient_check": {
            "step": 1e-6, "adjoint_forward_absolute_tolerance": 1e-10,
            "event_gradient_absolute_tolerance": 1e-6, "loss_gradient_absolute_tolerance": 1e-6,
            "policy": "Fourth-order event-time differences at gains .05 and .18. Train inputs before optimization, heldout inputs only after it. All four perturbations must share the nominal first-crossing segment."},
        "optimizer": {
            "outer_iterations": 16, "gain_box": [-.5, .5], "initial_step": 1.,
            "shrink": .5, "armijo": 1e-4, "maximum_backtracks": 12,
            "stationary_tolerance": 1e-12, "recomputed_loss_tolerance": 1e-12,
            "policy": "Only the actual discrete adjoint loss gradient drives projected descent. Recompute candidate losses even across event segments. No-event/unqualified candidates are rejected and retained. A stationary iteration is a recorded no-op; exhausted search ends with a failed completion gate. No quality-based early stop or best-checkpoint selection."},
        "quality": {"training_rmse_max": 1e-5, "heldout_rmse_max": 2e-5,
                    "training_loss_fraction_max": 1e-4, "gain_absolute_error_max": 1e-4},
        "continuous_reference": {
            "ordinary": {"method": "DOP853", "rtol": 2e-11, "atol": 2e-13, "max_step": 1/32},
            "refined": {"method": "DOP853", "rtol": 2e-12, "atol": 2e-14, "max_step": 1/64},
            "refinement_error_max": 1e-8, "discrete_time_error_max": 1e-4,
            "policy": "After training only: the same complete finite-N6 continuous RHS, accepted-node first downward brackets and Brent roots of the dense solution. Separate binary64 continuous reference, not an interval proof and not the trained discrete gradient."},
        "heldout_policy": "All heldout labels, predictions and derivative diagnostics are generated only after fixed training has ended; they never affect Armijo, update count, parameter choice, or stopping.",
        "loss": "Half the mean squared first-event-time error over the two training drives, in model-time units; no event-count surrogate or state-target objective.",
        "cooperative_study_seconds": 550.,
        "execution": {"cpu_cores": 1, "numeric_threads": 1, "memory_bytes": 2147483648,
                      "outer_limit_seconds": 600},
        "failure_policy": "All failed/no-event Armijo trials are retained. Every phase writes JSON/JSONL before proceeding. An exception or cooperative budget expiration yields an incomplete summary; the payload still packages available artifacts. No retries with changed data or thresholds.",
        "scope": "One-cell actual smooth-saturated finite-N6 SSPRK3 first-event learning; gain-only, fixed teacher and initial state, fixed train/heldout drives. Local fixed-event-segment derivatives. Not a reset/refractory model, general event-sequence smoothness proof, natural-data task, model-size scaling result, or optimizer speed comparison."}
    protocol_bytes = (json.dumps(protocol, indent=2, allow_nan=False)+"\n").encode()
    files = {name: {"sha256": sha(ROOT/name),
                    "base64": base64.b64encode((ROOT/name).read_bytes()).decode()} for name in names}
    files["learning/event_time_protocol_v1.json"] = {
        "sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "base64": base64.b64encode(protocol_bytes).decode()}
    manifest = {"schema": "hcsn-first-event-payload-manifest-v1",
                "files_sha256": {name: item["sha256"] for name, item in files.items()},
                "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
                "builder_sha256": sha(__file__)}
    encoded = base64.b64encode(zlib.compress(json.dumps(
        {"manifest": manifest, "files": files}, sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    script = '''"""Frozen first-event discrete-adjoint learning; retain failed executions."""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[name] = "1"
import base64
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import time
import traceback
import zlib
sys.dont_write_bytecode = True
started = time.perf_counter()
DATA = """PAYLOAD_DATA"""
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd() / "hcsn_event_time_v1"
root.mkdir(exist_ok=False)
inputs = root / "inputs"
inputs.mkdir()
for name, entry in archive["files"].items():
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("relative frozen paths required")
    raw = base64.b64decode(entry["base64"])
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("frozen event input SHA mismatch")
    path = inputs / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
with (root / "payload_manifest.json").open("x") as stream:
    stream.write(json.dumps(archive["manifest"], sort_keys=True, indent=2)+"\\n")
sys.path.insert(0, str(inputs/"learning"))
sys.argv = [str(inputs/"learning/event_time_probe.py"), "--output-dir", str(root/"results")]
exit_code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as error:
    exit_code = int(error.code or 0)
except BaseException as error:
    exit_code = 1
    with (root/"payload_error.json").open("x") as stream:
        stream.write(json.dumps({"type": type(error).__name__, "message": str(error),
                                "traceback": traceback.format_exc()}, indent=2)+"\\n")
finally:
    if (root/"results").exists():
        shutil.make_archive(str(root/"event_time_results_v1"), "zip", root/"results")
    receipt = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "protocol_sha256": archive["manifest"]["protocol_sha256"],
               "payload_seconds": time.perf_counter()-started, "runner_exit_code": exit_code,
               "outputs": {str(path.relative_to(root)): {"bytes": path.stat().st_size,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                           for path in root.rglob("*") if path.is_file() and inputs not in path.parents}}
    with (root/"payload_completed.json").open("x") as stream:
        stream.write(json.dumps(receipt, indent=2)+"\\n")
    print(json.dumps({"payload_complete": True, **receipt}), flush=True)
if exit_code:
    raise SystemExit(exit_code)
'''.replace("PAYLOAD_DATA", encoded)
    compile(script, str(payload_path), "exec")
    with protocol_path.open("xb") as stream:
        stream.write(protocol_bytes)
    with payload_path.open("x") as stream:
        stream.write(script)
    with manifest_path.open("x") as stream:
        stream.write(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    print(json.dumps({"protocol_sha256": sha(protocol_path), "payload_sha256": sha(payload_path),
                      "manifest_sha256": sha(manifest_path), "payload_bytes": payload_path.stat().st_size,
                      "teacher_or_student_rollouts_executed": False}))


if __name__ == "__main__":
    main()
