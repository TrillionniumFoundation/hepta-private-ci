"""Synthetic frozen-policy roundtrips and Python/native-export admission parity.

No training, private inputs, benchmark outputs or historical results are read.
An optional original source directory independently checks unchanged envelopes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import export_qvi_moment_policy as native
import infer_qvi_policy as inference
import joint_model as model
from fit_visible_policy import critic_identity, save_policy
from moment_profile import MomentProfile
from visible_moment_critic import VisibleMomentCritic


def run_checks(baseline_source=None):
    accepted, rejected, preserved = [], [], []
    with tempfile.TemporaryDirectory(prefix="hepta-policy-contract-") as temporary:
        root = Path(temporary)
        checkpoint = root/"model.npz"
        np.savez(checkpoint, **model.initialize("conditioned", 17, np.zeros(76)),
                 observed_fit_mean=np.zeros(64))
        model_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        for ridge in (.1, 1., 10.):
            critics, child = {}, "terminal-Emit"
            for depth in reversed(model.DEPTHS):
                names = ("Emit",) if depth == 64 else ("Emit", "Continue")
                coefficients = np.zeros((416, len(names)))
                coefficients[0] = [.4] if depth == 64 else [.4, .6]
                critic = VisibleMomentCritic(MomentProfile(4., -.0355, 1.), 64, 71, names,
                    np.zeros(415), np.ones(415), coefficients,
                    f"model:{model_sha};depth:{depth};ridge:{ridge};child:{child}")
                critics[depth], child = critic, critic_identity(critic)
            path = root/f"policy_{ridge}.npz"
            expected_sha = save_policy(path, critics, ridge, model_sha)
            loaded, loaded_sha = inference.load_policy(path, checkpoint)
            if loaded_sha != expected_sha:
                raise AssertionError("loader identity differs from the exact loaded bytes")
            for depth, got in zip(model.DEPTHS, loaded):
                want = critics[depth]
                if (got.target_policy_id != want.target_policy_id or got.action_names != want.action_names
                        or any(not np.array_equal(getattr(got, name), getattr(want, name))
                               for name in ("center", "scale", "coefficients"))):
                    raise AssertionError("valid policy words or identities changed")
            _, envelope, _ = native.export(checkpoint, "conditioned", path)
            digest = hashlib.sha256(envelope).hexdigest()
            if baseline_source is not None:
                script = ("import sys,hashlib;sys.path.insert(0,sys.argv[1]);"
                          "from export_qvi_moment_policy import export;"
                          "print(hashlib.sha256(export(sys.argv[2],'conditioned',sys.argv[3])[1]).hexdigest())")
                result = subprocess.run([sys.executable, "-c", script, str(baseline_source),
                    str(checkpoint), str(path)], check=True, text=True, capture_output=True)
                if result.stdout.strip() != digest:
                    raise AssertionError("admission fix changed the existing native envelope")
                preserved.append(ridge)
            accepted.append({"ridge": ridge, "native_envelope_bytes": len(envelope),
                             "policy_parameters_and_child_chain_preserved": True})
        with np.load(path, allow_pickle=False) as archive:
            original = {name: archive[name].copy() for name in archive.files}

        def reject(label, field, value):
            candidate = {name: array.copy() for name, array in original.items()}
            if value is None:
                del candidate[field]
            else:
                candidate[field] = value
            bad = root/(label+".npz")
            np.savez(bad, **candidate)
            for entry in (lambda: inference.load_policy(bad, checkpoint),
                          lambda: native.export(checkpoint, "conditioned", bad)):
                try:
                    entry()
                except ValueError:
                    pass
                else:
                    raise AssertionError("invalid policy admitted: "+label)
            rejected.append(label)

        cases = (
            ("fractional_budget", "budget_cap", np.array(71.5)),
            ("floating_budget", "budget_cap", np.array(71.)),
            ("boolean_budget", "budget_cap", np.array(True)),
            ("budget_vector", "budget_cap", np.array([71])),
            ("wrong_maximum_steps", "maximum_steps", np.array(63)),
            ("fractional_maximum_steps", "maximum_steps", np.array(64.5)),
            ("unsupported_ridge", "ridge", np.array(2.)),
            ("nonfinite_ridge", "ridge", np.array(np.nan)),
            ("ridge_vector", "ridge", np.array([10.])),
            ("wrong_eta", "eta", np.array(3.)),
            ("f32_eta", "eta", np.array(4., dtype=np.float32)),
            ("integer_eta", "eta", np.array(4)),
            ("wrong_reward_range", "reward_low", np.array(-.035)),
            ("wrong_depth_order", "depths", np.array([0, 32, 16, 64])),
            ("floating_depths", "depths", np.array(model.DEPTHS, dtype=float)),
            ("wrong_action_order", "action_names_d0", np.array(["Continue", "Emit"])),
            ("wrong_terminal_action", "action_names_d64", np.array(["Continue"])),
            ("wrong_model_binding", "model_checkpoint_sha256", np.array("0"*64)),
            ("wrong_child_binding", "target_policy_id_d0", np.array("unbound")),
            ("target_vector", "target_policy_id_d0", np.array([str(original["target_policy_id_d0"])])),
            ("stale_child_parameters", "coefficients_d64", original["coefficients_d64"]+.001),
            ("nonfinite_coefficients", "coefficients_d0", np.full((416, 2), np.nan)),
            ("wrong_coefficient_shape", "coefficients_d0", np.zeros((415, 2))),
            ("f32_coefficients", "coefficients_d0", original["coefficients_d0"].astype(np.float32)),
            ("zero_scale", "scale_d0", np.zeros(415)),
            ("negative_scale", "scale_d0", -np.ones(415)),
            ("nonfinite_center", "center_d0", np.full(415, np.inf)),
            ("missing_profile_field", "maximum_steps", None),
            ("extra_field", "undeclared", np.array(1)),
        )
        for case in cases:
            reject(*case)
    return {"passed": True, "synthetic_only": True, "valid_ridge_roundtrips": accepted,
            "rejected_by_both_python_and_export": rejected,
            "baseline_native_envelopes_identical_for_ridges": preserved,
            "benchmark_or_historical_outputs_read_or_changed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_checks(args.baseline_source)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "rejected": len(result["rejected_by_both_python_and_export"])}))
