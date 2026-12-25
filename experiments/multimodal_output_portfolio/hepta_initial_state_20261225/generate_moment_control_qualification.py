"""Package six original fitted policies and four explicit constant test fixtures.

No fit, candidate selection, dataset reading or native execution. The four
fixtures exercise every permitted exit, using one unchanged trained body.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from export_qvi_moment_policy import DEPTHS, export, sha
from export_qvi_output_model import probe_request, synthetic_observations


def generate(artifact_root, output):
    output.mkdir(parents=True, exist_ok=False)
    cases = []
    for arm in ("fixed", "conditioned"):
        model = artifact_root / "qvi_cloud_results_20261225" / f"{arm}_eta4_seed17" / "extracted/results/training/checkpoint.npz"
        for ridge in ("0p1", "1", "10"):
            policy = artifact_root / "qvi_policy_results_20261225" / f"{arm}_eta4_seed17" / f"policy_ridge_{ridge}.npz"
            cases.append({"name": f"{arm}_ridge_{ridge}", "arm": arm,
                "model_checkpoint": str(model), "policy_checkpoint": str(policy),
                "provenance": "original trained model and original frozen fitted policy"})
    first_model = Path(cases[0]["model_checkpoint"])
    model_sha = sha(first_model.read_bytes())
    fixtures = output / "untrained_policy_fixtures"; fixtures.mkdir()
    for stop, depth in enumerate(DEPTHS):
        arrays = {"schema": np.asarray("hepta.visible-moment-policy.v1"),
            "depths": np.asarray(DEPTHS), "eta": np.asarray(4.), "reward_low": np.asarray(-.0355),
            "reward_high": np.asarray(1.), "ridge": np.asarray(1.), "budget_cap": np.asarray(71),
            "maximum_steps": np.asarray(64), "model_checkpoint_sha256": np.asarray(model_sha)}
        child = "terminal-Emit"
        for index in range(3, -1, -1):
            d = DEPTHS[index]; names = ("Emit",) if index == 3 else ("Emit", "Continue")
            center, scale = np.zeros(415), np.ones(415)
            coefficients = np.zeros((416, len(names)))
            coefficients[0, 0] = .8 if index < stop else .2
            if index < 3:
                coefficients[0, 1] = .2 if index < stop else .8
            target = f"model:{model_sha};depth:{d};ridge:1.0;child:{child}"
            child = sha(target.encode() + b"".join(np.asarray(a, dtype="<f8").tobytes()
                                                 for a in (center, scale, coefficients)))
            for name, value in (("center", center), ("scale", scale), ("coefficients", coefficients),
                                ("target_policy_id", np.asarray(target)), ("action_names", np.asarray(names))):
                arrays[f"{name}_d{d}"] = value
        policy = fixtures / f"force_depth_{depth:02d}.npz"
        np.savez_compressed(policy, **arrays)
        cases.append({"name": f"fixture_force_depth_{depth:02d}", "arm": "fixed",
            "model_checkpoint": str(first_model), "policy_checkpoint": str(policy),
            "provenance": "original trained body; explicitly untrained constant-moment test fixture",
            "forced_depth": depth})
    for case in cases:
        directory = output / case["name"]; directory.mkdir(); (directory / "requests").mkdir()
        model_blob, policy_blob, manifest = export(Path(case["model_checkpoint"]), case["arm"], Path(case["policy_checkpoint"]))
        (directory / "model.hcsno").write_bytes(model_blob)
        (directory / "policy.hcsnc").write_bytes(policy_blob)
        requests = []
        for index, pixels in enumerate(synthetic_observations()):
            name = f"case{index:02d}.hcsni"; raw = probe_request(pixels, 0, .37)
            (directory / "requests" / name).write_bytes(raw)
            requests.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
        manifest.update(synthetic_requests=requests, provenance=case["provenance"],
                        qualification_inputs="four predefined synthetic observed-only images; no targets")
        (directory / "EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
        case["export_dir"] = str(directory)
        case["static_export_dir"] = str(artifact_root / "hcsn_output_validation_20261225" / f"trained_{case['arm']}_eta4_seed17")
        case["policy_sha256"] = manifest["policy_sha256"]
    result = {"schema": "hepta.hcsn.qvi.control-qualification-inputs.v1", "cases": cases,
        "native_requests": 40, "trained_policy_requests": 24, "untrained_policy_fixture_requests": 16,
        "source_sha256": {name: sha(Path(__file__).with_name(name).read_bytes()) for name in
            ("generate_moment_control_qualification.py", "export_qvi_moment_policy.py",
             "export_qvi_output_model.py", "verify_native_moment_control.py")},
        "fit_selection_or_dataset_evaluation": False}
    (output / "QUALIFICATION_INPUTS.json").write_text(json.dumps(result, indent=2)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = generate(args.artifact_root, args.output)
    print(json.dumps({"cases": len(result["cases"]), "native_requests": result["native_requests"]}))
