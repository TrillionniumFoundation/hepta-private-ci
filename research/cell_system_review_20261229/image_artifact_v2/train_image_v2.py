"""Frozen-budget real-pixel reconstruction; test results never select a checkpoint."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time

import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction"))
from image_artifacts_v2 import save_reconstructions, verify_sources
from fashion_data import canonical, sha, tensors
from image_models import changes, gradients, make_model, parameter_manifest, pinned_types


def write_json(path, value):
    path.write_bytes(canonical(value))


def save_tensors(path, value):
    torch.save(value, path)
    return dict(file=path.name, bytes=path.stat().st_size, sha256=sha(path.read_bytes()))


def metrics(reconstruction, images, labels):
    difference = reconstruction.double() - images.double()
    per_image = difference.square().mean(dim=(1, 2))
    mse = float(per_image.mean())
    per_class = {}
    for label in range(10):
        selected = per_image[labels == label]
        per_class[str(label)] = dict(count=selected.numel(), mse=float(selected.mean()) if selected.numel() else None)
    return dict(images=images.shape[0], pixels=images.numel(), mse=mse, mae=float(difference.abs().mean()),
                psnr_from_global_mse_db=-10*math.log10(mse) if mse > 0 else None,
                per_image_p90_mse=float(torch.quantile(per_image, .9)), per_class=per_class)


@torch.no_grad()
def predictions(model, images):
    values, latents = [], []
    for batch in images.split(32):
        output = model(batch)
        values.append(output["reconstruction"])
        latents.append(output["latent"])
    return torch.cat(values), torch.cat(latents)


def train_arm(kind, types, data, args, output, subset_sha):
    started = time.perf_counter()
    torch.manual_seed(args.seed)
    model = make_model(kind, types)
    initial = {name: parameter.detach().clone() for name, parameter in model.named_parameters()}
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=.001)
    generator = torch.Generator().manual_seed(args.seed + 10000)
    index_digest = hashlib.sha256()
    train_x, train_y = data["train"]
    validation_x, validation_y = data["validation"]
    model.eval()
    validation = metrics(predictions(model, validation_x)[0], validation_x, validation_y)
    history = [dict(step=0, validation=validation)]
    best_mse, best_step = validation["mse"], 0
    best = {name: value.detach().clone() for name, value in model.state_dict().items()}
    first_gradient = None
    train_loop_started = time.perf_counter()
    for step in range(1, args.steps + 1):
        model.train()
        indices = torch.randint(train_x.shape[0], (32,), generator=generator)
        index_digest.update(struct.pack("<" + "I"*32, *indices.tolist()))
        batch = train_x[indices]
        optimizer.zero_grad(set_to_none=True)
        loss = (model(batch)["reconstruction"] - batch).square().mean()
        if not torch.isfinite(loss):
            raise ValueError("nonfinite image training loss")
        loss.backward()
        if step == 1:
            first_gradient = gradients(model)
            if not first_gradient["passed"]:
                raise ValueError("active parameter gradient qualification failed")
        norm = torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1., error_if_nonfinite=True)
        optimizer.step()
        if step % args.eval_every == 0 or step == args.steps:
            model.eval()
            validation = metrics(predictions(model, validation_x)[0], validation_x, validation_y)
            history.append(dict(step=step, training_batch_mse=float(loss.detach()), pre_clip_gradient_norm=float(norm), validation=validation))
            if validation["mse"] < best_mse:
                best_mse, best_step = validation["mse"], step
                best = {name: value.detach().clone() for name, value in model.state_dict().items()}
    train_and_validation_seconds = time.perf_counter() - train_loop_started
    model.load_state_dict(best, strict=True)
    model.eval()
    changed = changes(model, initial)
    if not changed["inactive_unchanged"]:
        raise ValueError("frozen terminal parameters changed")
    checkpoint = save_tensors(output / (kind + ".pt"), model.state_dict())
    config = dict(schema="hepta.image-reconstruction-checkpoint.v1", model=model.configuration,
                  checkpoint=checkpoint, subset_sha256=subset_sha, seed=args.seed, selected_step=best_step)
    config_path = output / (kind + ".config.json")
    write_json(config_path, config)
    test_x, test_y = data["test"]
    test_started = time.perf_counter()
    with torch.no_grad():
        normal, latent = predictions(model, test_x)
        zero = model.decode(torch.zeros_like(latent))
        swapped = model.decode(latent.roll(1, dims=0))
        test = {name: metrics(value, test_x, test_y) for name, value in (("normal", normal), ("zero_state", zero), ("cyclic_swapped_state", swapped))}
        effects = dict(zero_output_max_abs_change=float((normal-zero).abs().max()),
                       swapped_output_max_abs_change=float((normal-swapped).abs().max()),
                       swap_vs_donor_reconstruction_max_abs_error=float((swapped-normal.roll(1, dims=0)).abs().max()),
                       swap_rule="cyclic shift by one over all 256 test states, fixed before results")
        reference = model(train_x[:8])["reconstruction"].clone()
    private_outputs = save_reconstructions(output / (kind + ".reconstructions.pt"),
                                  dict(test_original_pixels=test_x[:8], normal=normal[:8], zero_state=zero[:8], swapped_state=swapped[:8]))
    reference_pin = save_tensors(output / (kind + ".reload_reference.pt"), {"reconstruction": reference})
    return dict(kind=kind, seed=args.seed, parameters=parameter_manifest(model), selected_step=best_step,
                selected_by="minimum validation mean pixel MSE; ties keep earlier step", validation_history=history,
                first_update_gradient=first_gradient, selected_parameter_changes=changed, test=test, intervention_effects=effects,
                checkpoint=checkpoint, config=dict(file=config_path.name, sha256=sha(config_path.read_bytes())),
                reload_reference=reference_pin, private_reconstructions=private_outputs,
                train_image_presentations=args.steps*32, train_pixel_targets=args.steps*32*784,
                training_batch_index_sha256=index_digest.hexdigest(), train_and_validation_seconds=train_and_validation_seconds,
                test_and_output_seconds=time.perf_counter()-test_started, elapsed_seconds=time.perf_counter()-started)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--subset", required=True)
    parser.add_argument("--subset-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--eval-every", type=int, default=50)
    parser.add_argument("--seed", type=int, default=2953)
    args = parser.parse_args()
    if Path(args.repo).resolve() != ROOT:
        raise ValueError("V2 source repository must match this entry point")
    source_freeze = verify_sources(ROOT, args.source_freeze_sha256)
    if args.steps < 1 or args.eval_every < 1:
        raise ValueError("positive training budget required")
    output = Path(args.output).resolve()
    repo = Path(args.repo).resolve()
    if output.exists() or output == repo or repo in output.parents:
        raise ValueError("new private output directory outside scientific repository required")
    output.mkdir(parents=True)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    types = pinned_types(repo)
    started = time.perf_counter()
    source, data = tensors(args.subset, args.subset_sha256)
    mean_started = time.perf_counter()
    mean_image = data["train"][0].mean(dim=0, keepdim=True)
    mean_baseline = {split: metrics(mean_image.expand_as(data[split][0]), *data[split]) for split in ("validation", "test")}
    report = dict(schema="hepta.real-image-state-reconstruction.v2", artifact_source_freeze_sha256=source_freeze, completed=False, source=source, subset_sha256=args.subset_sha256,
                  configuration=dict(steps=args.steps, eval_every=args.eval_every, seed=args.seed, batch=32, lr=.001, threads=2),
                  environment=dict(torch=torch.__version__, python=platform.python_version(), device="cpu"),
                  training_mean_image_baseline=mean_baseline, mean_baseline_seconds=time.perf_counter()-mean_started, runs=[])
    try:
        for kind in ("hcsn_state", "mlp"):
            report["runs"].append(train_arm(kind, types, data, args, output, args.subset_sha256))
            write_json(output / "AGGREGATE.partial.json", report)
        if len({run["training_batch_index_sha256"] for run in report["runs"]}) != 1:
            raise ValueError("training batch stream mismatch")
        report.update(completed=True, elapsed_seconds=time.perf_counter()-started,
                      limitations=["Real 28x28 image reconstruction only; no cross-modal or NDU portfolio training.",
                                   "Standard dataset was already used elsewhere; held-out for this run, not source-new.",
                                   "Equal image update budget and near parameter counts, not equal measured wall time.",
                                   "HCSN final gate/out parameters are inactive but their forward products are still executed."])
        write_json(output / "AGGREGATE.json", report)
    except Exception as error:
        report["failure"] = dict(type=type(error).__name__, message=str(error))
        write_json(output / "AGGREGATE.partial.json", report)
        raise
    print(json.dumps(dict(completed=True, runs=len(report["runs"]), elapsed_seconds=report["elapsed_seconds"])))


if __name__ == "__main__":
    main()
