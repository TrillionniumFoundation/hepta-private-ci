"""Two fixed direct candidates; actual PNG/token payloads, no new selection."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile
import numpy as np
from PIL import Image, __version__ as pillow_version
from frozen_direct import model, sha, source_identity
import restart_core as core
import restart_io as records
from run_restart import qualification


def physical(parameters, batch, uniforms, destination):
    started = time.perf_counter()
    cache = model.forward(parameters, batch["centered"], "direct")
    p, missing = model.probabilities(cache["outputs"])
    images = batch["observed"].copy()
    images[:, model.MISSING] = missing[:, 0]
    words = np.rint(images * 255).astype(np.uint8)
    tokens = np.minimum((uniforms[:, None] >= np.cumsum(p[:, 0], axis=1)).sum(1), 9)
    decoded, payloads = [], []
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for i, context in enumerate(batch["indices"]):
            stream = io.BytesIO()
            Image.fromarray(words[i].reshape(8, 8)).save(stream, format="PNG")
            raw, text = stream.getvalue(), str(int(tokens[i])).encode("ascii")
            image_name, token_name = f"context_{int(context):04d}.png", f"context_{int(context):04d}.txt"
            archive.writestr(image_name, raw)
            archive.writestr(token_name, text)
            with Image.open(io.BytesIO(raw)) as image:
                if image.mode != "L" or image.size != (8, 8):
                    raise ValueError("Physical grayscale PNG shape changed")
                decoded.append(np.asarray(image, dtype=np.uint8).reshape(64).copy())
            if int(archive.read(token_name)) != tokens[i] or archive.read(image_name) != raw:
                raise AssertionError("Original physical payload changed in its archive")
            payloads.append({"index": int(context), "image_sha256": hashlib.sha256(raw).hexdigest(),
                             "token_sha256": hashlib.sha256(text).hexdigest()})
    decoded = np.stack(decoded)
    if not np.array_equal(words, decoded):
        raise AssertionError("PNG round trip changed physical pixels")
    arrays, metrics = core.exact_law(cache["outputs"], batch["labels"], batch["targets"], decoded)
    legacy = model.exact_output_law(cache["outputs"], batch["labels"], batch["targets"],
                                    batch["observed"], model.static_work("direct"), 4., quantize=True)
    moment_error = float(np.max(abs(arrays["exp_moment"] - legacy["exp_moment"][:, 0])))
    if moment_error > 2e-14:
        raise AssertionError("Physical exact token law differs from the frozen legacy formula")
    arrays.update(indices=batch["indices"], outputs=cache["outputs"], encoded=cache["encoded"],
                  features=cache["features"], token_uniforms=uniforms, sampled_tokens=tokens)
    metrics.update(sampled_correct_fraction=float(np.mean(tokens == batch["labels"])),
                   physical_pngs=len(decoded), physical_tokens=len(tokens), model_forward_examples=len(tokens),
                   qvi_tick_examples=0, legacy_moment_max_abs=moment_error,
                   execution_and_codec_seconds=time.perf_counter() - started)
    return arrays, metrics, payloads


def main():
    records.ensure_threads()
    parser = argparse.ArgumentParser()
    for name in ("inputs", "original-checkpoint", "original-summary", "checkpoint", "training-summary",
                 "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("checkpoint-sha256", "training-summary-sha256", "qualification-sha256", "source-manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    if source_identity()["manifest_sha256"] != args.source_manifest_sha256:
        raise ValueError("Owner-published source manifest differs")
    qualification(args.qualification, args.qualification_sha256)
    batch, run_id = records.data(args.inputs, "validation"), records.identity(args.seed)
    old, cost = records.original(args.seed, args.original_checkpoint, args.original_summary, batch["mean"])
    new, mean, meta = records.load(args.checkpoint, args.checkpoint_sha256, run_id)
    if sha(args.training_summary) != args.training_summary_sha256:
        raise ValueError("Complete first training summary identity differs")
    train = json.loads(args.training_summary.read_text())
    if (new.step != 240 or not core.same_words(mean, batch["mean"])
            or train["identity"] != run_id or train["status"] != "completed" or train["stop_step"] != 240
            or train["checkpoint_sha256"] != args.checkpoint_sha256 or train["original_cost_once"] != cost
            or train["qualification_sha256"] != args.qualification_sha256
            or train["cumulative_optimizer_seconds"] != meta["optimizer_seconds"]
            or train["validation_forward_examples"] != 0 or train["confirmation_forward_examples"] != 0
            or train["confirmation_metrics_computed"]):
        raise ValueError("Only the complete qualified fixed 240-update restart is admitted")
    args.output.mkdir(parents=True, exist_ok=False)
    uniforms = np.random.default_rng(202612274 + args.seed).random(256)
    candidates = []
    for name, state in (("original240", old), ("explicit_restart240", new)):
        arrays, metrics, payloads = physical(state.parameters, batch, uniforms, args.output / (name + ".payload.zip"))
        np.savez_compressed(args.output / (name + ".law.npz"), **arrays)
        (args.output / (name + ".payloads.json")).write_text(json.dumps(payloads, indent=2) + "\n")
        candidates.append({"candidate_id": name, "metrics": metrics,
            "law_sha256": sha(args.output / (name + ".law.npz")),
            "payload_archive_sha256": sha(args.output / (name + ".payload.zip")),
            "model_checkpoint_sha256": run_id["original"]["checkpoint"] if name == "original240" else args.checkpoint_sha256})
    result = {"schema": "hepta.direct-restart.validation.v1", "identity": run_id, "candidates": candidates,
        "restart_minus_original_ce": candidates[1]["metrics"]["root_ce_eta4"] - candidates[0]["metrics"]["root_ce_eta4"],
        "original_cost_once": cost, "new_optimizer_seconds": meta["optimizer_seconds"],
        "total_lineage_optimizer_seconds": cost["optimizer_seconds"] + meta["optimizer_seconds"],
        "total_lineage_updates": 480, "training_summary_sha256": args.training_summary_sha256,
        "selection_performed": False, "previous_study_choices_unchanged": True,
        "validation_rows": 256, "physical_pngs": 512, "physical_tokens": 512,
        "model_forward_examples": 512, "confirmation_forward_examples": 0, "confirmation_metrics_computed": False,
        "development_validation_reused": True, "fresh_generalization_claim": False,
        "wall_seconds": time.perf_counter() - started, "environment": records.environment(), "Pillow": pillow_version}
    (args.output / "comparison.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
