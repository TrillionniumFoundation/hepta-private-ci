"""Freeze-and-verify trained direct-to-HCSN parameter transfer on visible data."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from PIL import Image

import readout_model as model
from verify_readout import TEACHER_SHA


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def physical_law(outputs, observed, targets, labels, uniforms, name, archive):
    p, missing = model.legacy.probabilities(outputs)
    p, missing = p[:, 0], missing[:, 0]
    image = observed.copy()
    image[:, model.legacy.MISSING] = missing
    u8 = np.rint(image*255).astype(np.uint8)
    decoded = np.empty_like(u8)
    tokens = np.sum(uniforms[:, None] >= np.cumsum(p, axis=1), axis=1)
    tokens = np.minimum(tokens, 9)
    for index, pixels in enumerate(u8):
        stream = io.BytesIO()
        Image.fromarray(pixels.reshape(8, 8)).save(stream, format="PNG")
        payload = stream.getvalue()
        with Image.open(io.BytesIO(payload)) as opened:
            if opened.mode != "L" or opened.size != (8, 8):
                raise ValueError("wrong physical image contract")
            decoded[index] = np.asarray(opened).reshape(64)
        archive.writestr(f"{name}/{index:03d}.png", payload)
        archive.writestr(f"{name}/{index:03d}.txt", str(int(tokens[index])).encode("utf-8"))
    if not np.array_equal(u8, decoded):
        raise ValueError("PNG roundtrip changed pixels")
    quality = 1-np.mean((decoded.astype(np.float64)/255-targets)**2, axis=1)
    reward = .5*quality[:, None]-.0005*4+np.zeros_like(p)
    reward[np.arange(len(labels)), labels] += .5
    moments = np.sum(p*np.exp(-4*reward), axis=1)
    metrics = {"root_ce_eta4_common_cost": float(-np.log(np.mean(moments))/4),
               "mean_net_reward_common_cost": float(np.mean(np.sum(p*reward, axis=1))),
               "mean_correct_token_probability": float(np.mean(p[np.arange(len(labels)), labels])),
               "greedy_accuracy_diagnostic": float(np.mean(p.argmax(1)==labels)),
               "mean_image_mse": float(np.mean(1-quality)), "common_work": 4.,
               "sampled_accuracy_diagnostic": float(np.mean(tokens==labels))}
    return {"probabilities": p, "image_u8": decoded, "tokens": tokens,
            "reward_atoms_common_cost": reward, "exp_moments_common_cost": moments}, metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root/"TRANSFER_PROTOCOL.json").read_text())
    identity = protocol["source_runs"][str(args.seed)]
    if (sha(args.run/"checkpoint.npz") != identity["checkpoint_sha256"]
            or sha(args.run/"validation.npz") != identity["validation_sha256"]
            or sha(args.teacher) != TEACHER_SHA):
        raise ValueError("frozen source input identity mismatch")
    if args.output.exists():
        raise ValueError("retain original result: output must be new")
    args.output.mkdir(parents=True)
    started = time.perf_counter()
    raw = args.teacher.read_bytes()
    body = np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy()
    with np.load(args.run/"checkpoint.npz", allow_pickle=False) as z:
        if set(z.files) != set(model.DIRECT_SHAPES)|{"observed_fit_mean"}:
            raise ValueError("wrong source checkpoint layout")
        direct = {k: z[k].copy() for k in model.DIRECT_SHAPES}
        mean = z["observed_fit_mean"].copy()
    mapping_start = time.perf_counter()
    mapped = model.transfer_direct(direct, body)
    mapping_seconds = time.perf_counter()-mapping_start
    np.savez(args.output/"mapped_checkpoint.npz", **mapped, observed_fit_mean=mean,
             readout_profile=np.array(model.PROFILE_ID), source_checkpoint_sha256=np.array(identity["checkpoint_sha256"]))
    # Dataset values are first opened after the frozen parameter-only map exists.
    with np.load(args.run/"validation.npz", allow_pickle=False) as z:
        observed, targets, labels = z["observed"].copy(), z["targets"].copy(), z["labels"].copy()
        original_export, indices = z["outputs"].copy(), z["indices"].copy()
    if len(observed) != 256 or mean.shape != (64,) or np.any(mean[model.legacy.MISSING] != 0):
        raise ValueError("wrong validation or normalizer contract")
    centered = observed-mean
    caches = {"direct": model.legacy.forward(direct, centered, "direct"),
              "all_boundary_last8": model.forward(mapped, centered, depths=(0,)),
              "legacy_profile_reuse_negative_control": model.forward(mapped, centered, depths=(0,), profile="upper_mean_last8")}
    export_error = float(np.max(np.abs(caches["direct"]["outputs"]-original_export)))
    output_error = float(np.max(np.abs(caches["direct"]["outputs"]-caches["all_boundary_last8"]["outputs"])))
    uniforms = np.random.default_rng(202612270+args.seed).random(256)
    results, laws = {}, {}
    with zipfile.ZipFile(args.output/"physical_outputs.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, cache in caches.items():
            laws[name], results[name] = physical_law(cache["outputs"], observed, targets, labels, uniforms, name, archive)
    probability_error = float(np.max(np.abs(laws["direct"]["probabilities"]-laws["all_boundary_last8"]["probabilities"])))
    image_changes = int(np.sum(laws["direct"]["image_u8"] != laws["all_boundary_last8"]["image_u8"]))
    token_changes = int(np.sum(laws["direct"]["tokens"] != laws["all_boundary_last8"]["tokens"]))
    ce_error = abs(results["direct"]["root_ce_eta4_common_cost"]-results["all_boundary_last8"]["root_ce_eta4_common_cost"])
    passed = export_error <= 2e-11 and output_error <= 2e-11 and probability_error <= 2e-11 and image_changes == 0 and ce_error <= 2e-13
    arrays = {"indices": indices, "uniforms": uniforms}
    for name in caches:
        arrays[name+"__outputs"] = caches[name]["outputs"]
        arrays.update({name+"__"+key: value for key, value in laws[name].items()})
    np.savez_compressed(args.output/"paired_laws.npz", **arrays)
    source_summary = json.loads((args.run/"run_summary.json").read_text())
    report = {"schema": "hepta.hcsn.readout.trained-transfer-result.v1", "status": "passed" if passed else "failed",
              "seed": args.seed, "source_inputs": identity, "validation_rows": 256,
              "mapping_training_updates": 0, "mapping_reads_labels_or_examples": False,
              "source_training_updates": source_summary["updates"], "source_optimizer_seconds": source_summary["optimizer_seconds"],
              "extra_mapping_seconds": mapping_seconds, "wall_seconds": time.perf_counter()-started,
              "mapped_parameter_maximum": max(float(np.max(np.abs(a))) for a in mapped.values()),
              "source_export_reproduction_error": export_error, "mapped_output_error": output_error,
              "mapped_probability_error": probability_error, "changed_pixels": image_changes,
              "changed_paired_sampled_tokens": token_changes, "common_cost_ce_error": ce_error,
              "results": results,
              "mapped_old_tariff_ce": results["all_boundary_last8"]["root_ce_eta4_common_cost"]+.0005,
              "old_tariff_difference_is_not_acceleration": True,
              "confirmation_read": False, "candidate_selection_performed": False,
              "source_sha256": {p.name: sha(p) for p in (root/"readout_model.py", root/"evaluate_transfer.py", root/"TRANSFER_PROTOCOL.json")},
              "artifacts": {p.name: sha(p) for p in args.output.iterdir() if p.is_file()}}
    (args.output/"transfer_result.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise AssertionError("frozen transfer equivalence gate failed; original artifacts retained")


if __name__ == "__main__":
    main()
