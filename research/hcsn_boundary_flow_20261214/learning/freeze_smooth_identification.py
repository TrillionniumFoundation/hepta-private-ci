"""Seal one new four-state task and its payload before any learning run.

This program only generates fixed initial states/drives and packages source.
It never integrates the teacher or student, evaluates a loss, or tunes a rule.
"""
import base64
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def panel(seed, periods, table):
    rng = np.random.default_rng(seed)
    state = np.empty((4, 2, 4))
    state[..., 0] = rng.uniform(-.75, .2, (4, 2))
    state[..., 1] = rng.uniform(.05, 1.45, (4, 2))
    state[..., 2] = rng.uniform(-1.8, .5, (4, 2))
    state[..., 3] = rng.uniform(-1.7, .45, (4, 2))
    # Freeze physical a using one declared calibration amplitude, not a
    # teacher-dependent coordinate. Optimization reconstructs x at each e.
    anchor = .0004
    matrix = np.asarray(table["chebyshev_coefficients"])
    node = anchor * np.tanh(state[..., 2]) / table["liquidity_half"]
    state[..., 0] += np.polynomial.chebyshev.chebval(node, matrix[:, 0])
    phase = rng.uniform(-np.pi, np.pi, (4, 2))
    offset = rng.uniform(-.01, .01, (4, 2))
    ticks = np.arange(32)[:, None, None]
    drive = (offset[None] + .018 * np.sin(2 * np.pi * ticks / periods[0] + phase)
             + .012 * np.cos(2 * np.pi * ticks / periods[1] + phase / 2))
    if not np.isfinite(state).all() or not np.isfinite(drive).all() or np.max(np.abs(drive)) >= .05:
        raise ValueError("fixed panel finite/input contract")
    return {"seed": seed, "physical_initial_state": state.reshape(4, 8).tolist(),
            "initial_a_anchor_amplitude": anchor,
            "drive_by_step": drive.tolist(), "input_periods_in_steps": list(periods),
            "message_noise": [[.03, -.02], [-.02, .03], [5., -5.], [-5., 5.]],
            "message_noise_scope": "Known additive boundary-message perturbation, constant for each sample and cell; not observation-label noise."}


def main():
    protocol_path = HERE / "smooth_identification_protocol_v1.json"
    payload_path = HERE / "smooth_identification_payload_v1.py"
    manifest_path = HERE / "smooth_identification_payload_manifest_v1.json"
    if any(path.exists() for path in (protocol_path, payload_path, manifest_path)):
        raise FileExistsError("frozen outputs already exist")
    table = json.loads((ROOT / "reference/liquidity_field_table_v1.json").read_text())
    old_box_path = HERE / "box_gn_identification_protocol_v1.json"
    old_box = json.loads(old_box_path.read_text())
    box_keys = ["outer_iterations", "maximum_attempts_per_iteration", "initial_damping", "minimum_damping",
                "maximum_damping", "normal_diagonal_floor", "initial_radius", "minimum_radius", "maximum_radius",
                "acceptance_ratio_min", "poor_ratio", "good_ratio", "poor_radius_factor", "poor_damping_factor",
                "good_damping_factor", "good_boundary_radius_factor", "trust_boundary_fraction",
                "projected_half_gradient_noop_tolerance", "qp_feasibility_tolerance", "qp_projected_kkt_tolerance"]
    source_names = ["confinement.py", "causal_network.py", "smooth_receiver.py", "reference/liquidity_field.py",
                    "reference/liquidity_field_table_v1.json", "learning/smooth_learning_core.py",
                    "learning/box_qp4.py", "learning/independent_box_qp4_bounds.py", "learning/smooth_learning_optimizers.py",
                    "learning/smooth_learning_preflight.py", "learning/run_smooth_identification.py",
                    "learning/freeze_smooth_identification.py", "learning/box_gn_identification_protocol_v1.json"]
    protocol = {
        "schema": "hcsn-smooth-four-state-identification-protocol-v1",
        "task": "four_state_actual_n6_known_message_noise",
        "frozen_before_learning_execution": True,
        "selection_policy": "One teacher and input panel chosen by design, without teacher/student rollouts, loss inspection, or hyperparameter tuning. Prior three-state outcomes informed the inherited optimizer choices, not this task's outcomes.",
        "source_sha256": {name: sha(ROOT / name) for name in source_names},
        "graph": [[0., 1.], [1., 0.]],
        "teacher_theta": [.28, .9, .00042, 2.],
        "student_initial_theta": [.12, .5, .00035, 1.],
        "parameter_names": ["coupling_gain", "eta", "boundary_amplitude", "receiver_ratio"],
        "parameter_map": "theta=(.5*u0,.3+.9*u1,.0003+.00019*u2,.5+2.5*u3)",
        "parameter_lower": [-1., 0., 0., 0.], "parameter_upper": [1., 1., 1., 1.],
        "dtype": "float64", "device": "cpu", "threads": 1, "dt": 1/128,
        "steps": 32, "observed_steps": [4, 8, 16, 32], "channel_scales": [1.3, 1.62, 2.6, 2.6],
        "panels": {"train": panel(2026121457, (13., 19.), table),
                   "heldout": panel(2026121458, (11., 23.), table)},
        "target_contract": "Only physical(a,h,z,w) at four declared steps enters the objective. No SSPRK internal states, individual increments, teacher parameters, or derivatives are supplied as training targets. Full state labels are noise-free outputs of this same finite-N6 model; known message perturbations are inputs.",
        "physical_coordinate_contract": "Initial physical a is fixed independently of optimized e; initial x=a-b(z,e), P0_x,e=-b_e and Q0_x,z=-b_z. Every observation a=x+b(z,e) adds b_z and direct b_e. Four-state forward sensitivities and reverse discrete adjoints share the actual step A/B.",
        "backend_contract": "Both directions call unchanged SmoothNoisyFlow.step. Receiver derivatives propagate all actual six unclipped Newton stages, endpoint/width and sender/calibration e chains. The underlying neural local derivative uses the same retained complex-step implementation for both methods. Neither direction replaces N6 by a clean implicit identity.",
        "common_train_gate": {"normalized_mse_max": .005**2, "fraction_of_initial_mse_max": .1},
        "heldout_gate": {"normalized_mse_max": .005**2, "fraction_of_initial_mse_max": .1},
        "heldout_policy": "Generate heldout teacher and evaluate initial/final student only after each training run stops. Never use heldout for updates, damping, acceptance, stopping, teacher selection or retry policy.",
        "adjoint_adam": {"maximum_updates": 128, "learning_rate": .06, "learning_rate_after_update80": .02,
                         "betas": [.9, .999], "epsilon": 1e-8, "weight_decay": 0.,
                         "parameter_projection": "same normalized physical box; no sigmoid"},
        "box_gn": {key: old_box[key] for key in box_keys},
        "box_gn_changes": "Only dimension3->4, 27->81 faces and this new physical parameter box. Inherited damping/radius/acceptance rules and common-quality stop unchanged. Every evaluated candidate includes its full forward Jacobian, including rejected candidates.",
        "initial_gradient_check": {"forward_vs_adjoint_absolute_tolerance": 1e-10,
                                   "normalized_parameter_central_step": 2e-5,
                                   "physical_initial_central_step": 2e-6,
                                   "parameter_gradient_absolute_tolerance": 5e-8,
                                   "residual_jacobian_absolute_tolerance": 2e-7,
                                   "initial_gradient_absolute_tolerance": 5e-8,
                                   "scope": "All four normalized parameters and all eight physical initial coordinates of train sample0; actual N6 primal differences. Gradient preflight has no learning updates or heldout target."},
        "method_order": ["adjoint_adam", "box_gn"],
        "per_method_training_window_seconds": 210., "per_method_complete_budget_seconds": 240.,
        "whole_training_window_seconds": 500., "whole_payload_budget_seconds": 540.,
        "official_job_limit_seconds": 600, "official_cpu_cores": 1, "official_memory_gib": 2,
        "timing_contract": "Each method starts before fresh flow preparation and train-teacher generation. Include baseline plus shared forward/reverse gradient comparison, every update and every candidate Jacobian/81-face QP, final common forward/reverse sensitivity diagnostic, and heldout teacher/initial/final evaluation. Initial/final singular values are diagnostic only. Common imports, source validation, independent finite-difference preflight and QP checks are separately reported, plus whole payload cost. Queue/launch latency is not optimizer compute. A 210s fresh-start training cutoff reserves time for finalization; all failure/partial outputs remain.",
        "claim_policy": "One new same-model four-state identification task, four train trajectories and four new initial/input heldout trajectories, one timing pair. Report a cost ratio only after both methods satisfy identical train and heldout gates and targets/baselines match. This establishes at most finite actual learning of this operator on the specified full-state task. No parameter-identification uniqueness, arbitrary task, semantic-label-only pretraining, robust speed advantage, natural multimodal data or foundation-model claim. Forward GN uses derivatives and iterative solves; it is not derivative-free weight editing."
    }
    with protocol_path.open("x") as stream:
        stream.write(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    files = {}
    for name in source_names + ["learning/" + protocol_path.name]:
        raw = (ROOT / name).read_bytes()
        files[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "base64": base64.b64encode(raw).decode()}
    manifest = {"schema": "hcsn-smooth-identification-payload-manifest-v1",
                "files_sha256": {name: entry["sha256"] for name, entry in files.items()},
                "protocol_sha256": sha(protocol_path), "builder_sha256": sha(__file__)}
    encoded = base64.b64encode(zlib.compress(json.dumps({"manifest": manifest, "files": files},
                                                       sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    script = '''"""Frozen actual four-state N6 learning; one official serial CPU pair."""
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
root = Path.cwd() / "hcsn_smooth_identification_v1"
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
runner = runpy.run_path(str(inputs / "learning/run_smooth_identification.py"), run_name="hcsn_smooth_learning_runner")
arguments = ["--protocol", str(inputs / "learning/smooth_identification_protocol_v1.json"),
             "--manifest", str(manifest), "--output", str(root / "smooth_identification.cpu.v1.json"),
             "--progress", str(root / "smooth_identification.cpu.v1.progress.jsonl")]
exit_code = 0
try:
    runner["main"](arguments, payload_started=started)
except SystemExit as error:
    exit_code = int(error.code or 0)
finally:
    receipt = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "protocol_sha256": archive["manifest"]["protocol_sha256"],
               "payload_seconds": time.perf_counter() - started,
               "runner_exit_code": exit_code,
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
    print(json.dumps({"protocol_sha256": sha(protocol_path), "manifest_sha256": sha(manifest_path),
                      "payload_sha256": sha(payload_path), "payload_bytes": payload_path.stat().st_size,
                      "learning_or_teacher_integration_executed": False}))


if __name__ == "__main__":
    main()
