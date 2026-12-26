"""Confirm frozen validation choices and actual serialized joint outputs.

Selected identities are read from a hashed selection file. No refitting or
policy reselection uses the confirmation returns in this program.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from PIL import Image

from categorical_sampling import sample_tokens
import infer_qvi_policy as infer
import joint_model as model
from train_qvi_study import load_inputs


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serialize_and_score(execution, observed, targets, labels, indices, output, seed):
    start = time.perf_counter()
    token_p, missing = model.probabilities(execution["outputs"][:, None, :])
    token_p, missing = token_p[:, 0], missing[:, 0]
    image = observed.copy()
    image[:, model.MISSING] = missing
    quantized = np.rint(image*255).astype(np.uint8)
    decoded = np.empty_like(quantized)
    rng = np.random.default_rng(seed)
    uniforms = rng.uniform(size=len(labels))
    sampled = sample_tokens(token_p, uniforms)
    png_hashes = []
    with zipfile.ZipFile(output.with_suffix(".outputs.zip"), "x", zipfile.ZIP_DEFLATED) as archive:
        for i, index in enumerate(indices):
            buffer = io.BytesIO()
            Image.fromarray(quantized[i].reshape(8, 8)).save(buffer, format="PNG")
            raw = buffer.getvalue()
            with Image.open(io.BytesIO(raw)) as read:
                if read.format != "PNG" or read.mode != "L" or read.size != (8, 8):
                    raise AssertionError("output codec profile drift")
                decoded[i] = np.asarray(read, dtype=np.uint8).ravel()
            archive.writestr(f"{int(index):04d}.png", raw)
            archive.writestr(f"{int(index):04d}.txt", str(int(sampled[i])).encode("utf-8"))
            png_hashes.append(hashlib.sha256(raw).hexdigest())
    if not np.array_equal(decoded, quantized):
        raise AssertionError("PNG roundtrip changed pixels")
    mse = np.mean((decoded.astype(np.float64)/255-targets)**2, axis=1)
    rewards = (.5*(1-mse)-model.PRICE*execution["charged_work"])[:, None]+np.zeros_like(token_p)
    rewards[np.arange(len(labels)), labels] += .5
    moments = np.sum(token_p*np.exp(-4*rewards), axis=1)
    if not np.isfinite(moments).all() or np.any(moments <= 0):
        raise AssertionError("invalid terminal joint law")
    np.savez_compressed(output.with_suffix(".atoms.npz"), indices=indices, token_probabilities=token_p,
                        decoded_pixels=decoded, reward_atoms=rewards, moments=moments,
                        charged_work=execution["charged_work"], exit_depth=execution["exit_depth"],
                        controller_calls=execution["controller_calls"], sampled_tokens=sampled,
                        png_sha256=np.asarray(png_hashes), outputs=execution["outputs"])
    summary = {"root_ce": float(-np.log(moments.mean())/4),
               "mean_conditional_ce": float(-np.log(moments).mean()/4),
               "mean_correct_token_probability": float(token_p[np.arange(len(labels)), labels].mean()),
               "argmax_token_accuracy_diagnostic": float(np.mean(token_p.argmax(1) == labels)),
               "mean_png_image_mse": float(mse.mean()),
               "mean_charged_work": float(execution["charged_work"].mean()),
               "maximum_charged_work": int(execution["charged_work"].max()),
               "qvi_tick_examples": execution["qvi_tick_examples"],
               "controller_calls": int(execution["controller_calls"].sum()),
               "exit_counts": {str(d): int(np.sum(execution["exit_depth"] == d)) for d in model.DEPTHS},
               "inference_wall_seconds": execution["wall_seconds"],
               "serialization_scoring_wall_seconds": time.perf_counter()-start,
               "maximum_mass_error": execution["maximum_mass_error"],
               "expected_first_passage_events": execution["expected_first_passage_events"],
               "png_roundtrip_examples": len(labels), "png_roundtrip_exact": True,
               "probability_mass_max_error": float(np.max(np.abs(token_p.sum(1)-1))),
               "artifacts": {suffix: {"sha256": sha(output.with_suffix(suffix)),
                                        "bytes": output.with_suffix(suffix).stat().st_size}
                             for suffix in (".atoms.npz", ".outputs.zip")}}
    return summary, moments


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--policy-directory", type=Path, required=True)
    parser.add_argument("--selection-sha256", required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    selection_path = args.policy_directory/"selection.json"
    if sha(selection_path) != args.selection_sha256:
        raise ValueError("selection differs from preconfirmation freeze")
    selection = json.loads(selection_path.read_text())
    run = json.loads((args.run/"run_summary.json").read_text())
    checkpoint = args.run/"checkpoint.npz"
    if selection["model_checkpoint_sha256"] != sha(checkpoint) or run["checkpoint_sha256"] != sha(checkpoint):
        raise ValueError("selected model checkpoint drift")
    ids = [c["candidate_id"] for c in selection["candidates"]]
    if len(ids) != len(set(ids)) or selection["selected_candidate_id"] not in ids:
        raise ValueError("invalid frozen candidate set")
    if any(not x.replace("_", "").replace("-", "").isalnum() for x in ids):
        raise ValueError("candidate id is not a safe artifact name")
    args.output.mkdir(parents=True, exist_ok=False)
    parameters, mean = infer.load_model(checkpoint, run["arm"])
    images, observed, labels, order, source_mean = load_inputs(args.inputs)
    if not np.array_equal(mean, source_mean):
        raise ValueError("training-only normalizer identity mismatch")
    indices = order[1280:1797]
    results, moments = {}, {}
    start = time.perf_counter()
    for j, candidate in enumerate(selection["candidates"]):
        name = candidate["candidate_id"]
        if candidate["kind"] in ("static", "direct"):
            execution = infer.infer_static(parameters, mean, run["arm"], observed[indices],
                                            0 if candidate["kind"] == "direct" else int(candidate["static_depth"]))
        elif candidate["kind"] == "dynamic":
            relative = Path(candidate["policy_path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("policy path escapes its frozen directory")
            path = args.policy_directory/relative
            if sha(path) != candidate["policy_sha256"]:
                raise ValueError("policy bytes changed after validation")
            critics, _ = infer.load_policy(path, checkpoint)
            execution = infer.infer_dynamic(parameters, mean, observed[indices], critics)
        else:
            raise ValueError("unknown frozen candidate kind")
        results[name], moments[name] = serialize_and_score(execution, observed[indices], images[indices],
            labels[indices], indices, args.output/name, 202612257+j)
        print(json.dumps({"candidate_id": name, **results[name]}), flush=True)
    selected = selection["selected_candidate_id"]
    baseline = min((c for c in selection["candidates"] if c["kind"] in ("static", "direct")),
                   key=lambda c: (-c["validation"]["root_ce_eta4"], c["validation"]["mean_work"], ids.index(c["candidate_id"])))
    baseline_id = baseline["candidate_id"]
    rng = np.random.default_rng(202612258)
    draws = rng.integers(0, len(indices), size=(2000, len(indices)))
    differences = -np.log(moments[selected][draws].mean(1))/4+np.log(moments[baseline_id][draws].mean(1))/4
    summary = {"schema": "hepta.qvi.confirmation.v1", "run_arm": run["arm"], "run_eta": run["eta"],
               "run_seed": run["seed"], "selection_sha256": args.selection_sha256,
               "checkpoint_sha256": sha(checkpoint), "rows": len(indices),
               "selected_candidate_id": selected, "validation_selected_static_id": baseline_id,
               "selected_minus_static_root_ce": results[selected]["root_ce"]-results[baseline_id]["root_ce"],
               "paired_bootstrap_95_percentile_interval": np.quantile(differences, [.025, .975]).tolist(),
               "bootstrap_scope": "descriptive resampling of the fixed 517 contexts; benchmark previously used in the project",
               "candidates": results, "confirmation_reselection": False,
               "wall_seconds": time.perf_counter()-start,
               "source_sha256": {p.name: sha(p) for p in [Path(__file__), Path(infer.__file__), Path(model.__file__), Path(model.q.__file__), Path(__file__).with_name("categorical_sampling.py")]}}
    (args.output/"confirmation.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "candidates"}), flush=True)


if __name__ == "__main__":
    main()
