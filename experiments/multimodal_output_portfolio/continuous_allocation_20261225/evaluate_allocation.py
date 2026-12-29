"""Frozen validation-only union; real PNG bytes and complete token laws."""
import argparse
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from PIL import Image, __version__ as pillow_version

import allocation_study as study
import train_allocation as trainer


def root_ce(probabilities, rewards):
    terms = np.log(probabilities)-4*rewards
    maximum = float(np.max(terms))
    return -(maximum+np.log(np.sum(np.exp(terms-maximum)))-np.log(len(probabilities)))/4


def physical_law(outputs, batch, charged_work, archive, prefix):
    probabilities, missing = study.a.model.legacy.probabilities(outputs)
    if not np.isfinite(probabilities).all() or np.any(probabilities <= 0):
        raise FloatingPointError("invalid categorical token support")
    image = batch["observed"].copy()
    image[:, study.a.model.legacy.MISSING] = missing
    pixels = np.rint(image*255).astype(np.uint8)
    for index, row in enumerate(pixels):
        buffer = io.BytesIO()
        Image.fromarray(row.reshape(8, 8)).save(buffer, format="PNG")
        raw = buffer.getvalue()
        with Image.open(io.BytesIO(raw)) as decoded:
            restored = np.array(decoded)
        if not np.array_equal(restored, row.reshape(8, 8)):
            raise AssertionError("PNG roundtrip changed physical pixels")
        archive.writestr(f"{prefix}/{index:04d}.png", raw)
    mse = np.mean((pixels.astype(np.float64)/255-batch["full_targets"])**2, axis=1)
    rewards = np.broadcast_to(.5*(1-mse[:, None])-.0005*charged_work, probabilities.shape).copy()
    rewards[np.arange(len(rewards)), batch["labels"]] += .5
    common_rewards = rewards+.0005*charged_work-.0005*4
    return {"probabilities": probabilities, "pixels": pixels, "reward_atoms": rewards,
            "image_mse": mse, "common_work4_reward_atoms": common_rewards}, {
        "root_ce_eta4": float(root_ce(probabilities, rewards)),
        "root_ce_common_work4": float(root_ce(probabilities, common_rewards)),
        "mean_correct_probability": float(probabilities[np.arange(len(rewards)), batch["labels"]].mean()),
        "mean_image_mse": float(mse.mean()), "work": charged_work,
        "contexts": len(rewards), "token_atoms_per_context": 10}


def admitted_model(entry, parent, seed, qualification_sha):
    identity = {"schema": "hepta.continuous-allocation.projected-training.v1", "arm": entry["arm"],
                "seed": seed, "source_sha256": study.source_identity(), "inputs_sha256": study.INPUT_SHA,
                "mapped_sha256": study.MAPPED_SHA[seed], "qualification_sha256": qualification_sha}
    parameters, mean, metadata = trainer.load_checkpoint(parent/entry["path"], entry["sha256"], identity)
    references = entry["segment_summaries"]
    if not 1 <= len(references) <= 4:
        raise ValueError("missing allocation training segment lineage")
    previous, records = None, []
    for index, reference in enumerate(references, 1):
        path = parent/reference["path"]
        if study.sha(path) != reference["sha256"]:
            raise ValueError("changed allocation segment summary")
        summary = json.loads(path.read_text())
        if (any(summary.get(k) != v for k, v in identity.items()) or summary["segment"] != index
                or summary["confirmation_rows_forwarded"] != 0 or summary["validation_rows_forwarded"] != 0):
            raise ValueError("invalid allocation training-only lineage")
        if index < len(references) and (summary["status"] != "segment_completed"
                                      or summary["accepted_updates"] != 60*index):
            raise ValueError("attempt to resume a terminal search result")
        if summary.get("previous_checkpoint_sha256") != previous:
            raise ValueError("allocation segment predecessor differs")
        previous = summary["checkpoint_sha256"]
        records.append(summary)
    terminal = records[-1]
    if (terminal["status"] not in ("completed", "zero_projected_step", "search_exhausted")
            or terminal["checkpoint_sha256"] != entry["sha256"]
            or terminal["accepted_updates"] != metadata["accepted_updates"]
            or terminal["cumulative_optimizer_seconds"] != metadata["cumulative_optimizer_seconds"]):
        raise ValueError("allocation model is not an admitted final or recorded early stop")
    return parameters, mean, terminal


def select(candidates, *, fixed_only=False):
    ids = [i for i, row in enumerate(candidates) if not fixed_only or row["execution_arm"] != "feedback"]
    if not ids:
        raise ValueError("empty candidate class")
    return min(ids, key=lambda i: (-candidates[i]["validation"]["root_ce_eta4"],
                                 candidates[i]["validation"]["work"], i))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoints", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--mapped", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--direct-summary", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.checkpoints.read_text())
    qualification = json.loads(args.qualification.read_text())
    if (manifest.get("schema") != "hepta.continuous-allocation.checkpoint-set.v1"
            or manifest.get("seed") != args.seed
            or [m["arm"] for m in manifest["models"]] != list(study.ARMS)
            or qualification.get("status") != "passed" or qualification.get("source_sha256") != study.source_identity()):
        raise ValueError("complete six-model frozen allocation cohort is required")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    batch = study.load_split(args.inputs, "validation")
    direct_source = json.loads(args.direct_summary.read_text())
    expected_direct = {17: "f5a4fc938ee783f855c6e7160eb7489a307a6fe5066ab8c3c131a5a02baafd64",
                       71: "b2f5db2f804fa6c26d901cefc586b88acfe9eecfae93c7e9946a14c1e38c03f6"}
    expected_summary = {17: "329832e42e14811cf104972b036458a6be4587303e769ff722d6114bd839c81c",
                        71: "fe980b0c4ea07a20d0865d06a2fda512e89cb5752ed03bc95133b484dda0e4f6"}
    if (study.sha(args.direct_summary) != expected_summary[args.seed]
            or direct_source["checkpoint_sha256"] != expected_direct[args.seed]
            or direct_source["inputs_sha256"] != study.INPUT_SHA or direct_source["updates"] != 240):
        raise ValueError("source direct-training cost identity differs")
    candidates, models, total_ticks = [], [], 0
    with zipfile.ZipFile(args.output/"physical_outputs.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for entry in manifest["models"]:
            parameters, mean, summary = admitted_model(entry, args.checkpoints.parent, args.seed, study.sha(args.qualification))
            if not np.array_equal(mean, batch["mean"]):
                raise ValueError("validation normalizer differs from model-fit normalizer")
            models.append(summary)
            for arm in study.ARMS:
                identifier = entry["arm"]+"__"+arm
                cache = study.forward(parameters, batch["centered"], arm)
                law, metrics = physical_law(cache["outputs"], batch, cache["charged_work"], archive, identifier)
                total_ticks += cache["qvi_tick_examples"]
                np.savez(args.output/(identifier+".npz"), **law,
                         shares=np.stack([node["share"] for node in cache["nodes"]]))
                candidates.append({"candidate_id": identifier, "trained_arm": entry["arm"],
                                   "execution_arm": arm, "checkpoint_sha256": entry["sha256"],
                                   "validation": metrics, "allocation_calls": cache["allocation_calls"]})
        parameters = study.initialize(args.seed, args.mapped)
        base = {k: parameters[k] for k in study.a.BASE_KEYS}
        output = study.a.model.forward(base, batch["centered"], depths=(0,))["outputs"][:, 0]
        law, metrics = physical_law(output, batch, 4, archive, "mapped_no_update")
        np.savez(args.output/"mapped_no_update.npz", **law)
        candidates.append({"candidate_id": "mapped_no_update", "trained_arm": "source_direct",
                           "execution_arm": "depth0", "checkpoint_sha256": study.MAPPED_SHA[args.seed],
                           "validation": metrics, "allocation_calls": 0})
    if len(candidates) != 37:
        raise AssertionError("incomplete allocation candidate union")
    selected, baseline = select(candidates), select(candidates, fixed_only=True)
    result = {"schema": "hepta.continuous-allocation.validation.v1", "seed": args.seed,
              "source_sha256": study.source_identity(), "candidates": candidates,
              "selected_candidate_id": candidates[selected]["candidate_id"],
              "best_fixed_candidate_id": candidates[baseline]["candidate_id"],
              "gain_vs_best_fixed": candidates[selected]["validation"]["root_ce_eta4"]-candidates[baseline]["validation"]["root_ce_eta4"],
              "models": models, "source_direct_cost_once_per_seed": direct_source,
              "new_optimizer_seconds": sum(m["cumulative_optimizer_seconds"] for m in models),
              "validation_qvi_tick_examples": total_ticks, "validation_rows": 256,
              "physical_pngs": 37*256, "confirmation_rows_forwarded": 0,
              "wall_seconds": time.perf_counter()-started, "numpy": np.__version__, "Pillow": pillow_version,
              "validation_reused_for_methodology": True, "generalization_claim": False}
    (args.output/"selection.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("candidates", "models", "source_sha256", "source_direct_cost_once_per_seed")}))


if __name__ == "__main__":
    main()
