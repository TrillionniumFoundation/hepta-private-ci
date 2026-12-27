"""Local edit directions versus a global-loss comparator; never trains weights.

Autograd is used only for this independent diagnostic. Large-model results use
an FP32 shadow of the stored checkpoint, not derivatives of rounded BF16
instructions. Every isolated body perturbation is restored before proceeding.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import torch
from config import HCSNConfig
from model import HCSNStem
from weight_edit_train import EditConfig, HeadTarget, WeightSpaceTrainer, objective


def digest_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def losses(result, targets):
    """Campaign component means/head weights, preserving the shadow dtype."""
    per_head, weighted, denominator = {}, [], 0.0
    for name, target in targets.items():
        if target.kind != "mse":
            raise ValueError("Numeric MSE protocol only")
        p = result["heads"][name]
        y = target.values.to(device=p.device, dtype=p.dtype)
        mask = target.mask.to(p.device).bool()
        if mask.ndim == p.ndim - 1:
            mask = mask.unsqueeze(-1)
        mask = torch.broadcast_to(mask, p.shape)
        if not mask.any():
            continue
        sigma = torch.as_tensor(target.scale, device=p.device, dtype=p.dtype)
        value = 0.5 * (((p - y) / sigma)[mask]).square().mean()
        per_head[name] = value
        weighted.append(target.weight * value)
        denominator += target.weight
    if not weighted:
        raise ValueError("No active labels")
    return sum(weighted) / denominator, per_head


def summarize_direction(grads, parameters, proposals):
    by_identity = {id(p): g for p, g in zip(parameters, grads)}
    dot = gnorm = dnorm = 0.0
    modules = []
    for p in proposals:
        gw, dw = by_identity[id(p.module.weight)].double(), p.delta_weight.double()
        gd = float((gw[:, p.start:p.end] * dw).sum().item())
        gn, dn = float(gw.square().sum().item()), float(dw.square().sum().item())
        if p.original_bias is not None:
            gb, db = by_identity[id(p.module.bias)].double(), p.delta_bias.double()
            gd += float((gb * db).sum().item())
            gn += float(gb.square().sum().item())
            dn += float(db.square().sum().item())
        dot, gnorm, dnorm = dot + gd, gnorm + gn, dnorm + dn
        denom = (gn * dn) ** 0.5
        modules.append({"module": p.name, "column_start": p.start, "column_end": p.end,
                        "directional_derivative": gd,
                        "cosine_to_negative_gradient": -gd / denom if denom else None})
    denom = (gnorm * dnorm) ** 0.5
    return {"directional_derivative": dot,
            "cosine_to_negative_gradient": -dot / denom if denom else None,
            "gradient_norm_on_selected_full_modules": gnorm ** 0.5,
            "proposal_norm": dnorm ** 0.5, "is_first_order_descent": dot < 0,
            "modules": modules}


@torch.no_grad()
def temporary_direction(proposals, alpha):
    for p in proposals:
        p.module.weight[:, p.start:p.end].copy_(
            p.original_weight + alpha * p.delta_weight.to(p.original_weight.dtype))
        if p.original_bias is not None:
            p.module.bias.copy_(p.original_bias + alpha * p.delta_bias.to(p.original_bias.dtype))


def probe(model, trainer, x, targets, layer, *, finite_difference=None):
    for p in model.parameters():
        p.requires_grad_(False)
    with torch.no_grad():
        cached = model(x, return_edit_cache=True, cache_blocks=[layer])
        proposals = trainer._body_proposals(layer, cached["cache"]["blocks"][layer], targets)
    if not proposals:
        raise ValueError("Empty body proposal")
    del cached
    parameters = []
    for p in proposals:
        parameters.append(p.module.weight)
        if p.original_bias is not None:
            parameters.append(p.module.bias)
    if len({id(p) for p in parameters}) != len(parameters):
        raise ValueError("Duplicate parameter in direction")
    for p in parameters:
        p.requires_grad_(True)
    result = model(x)
    total, per_head = losses(result, targets)
    reference, _ = objective(result["hidden"], dict(model.heads.items()), targets)
    out = {"layer": layer, "shadow_loss_before": float(total.detach()),
           "production_objective_abs_difference": float((total - reference).abs().detach()),
           "direction_scope": "one block's four matrices, rotating columns and biases; heads/input fixed",
           "total": summarize_direction(torch.autograd.grad(total, parameters, retain_graph=True), parameters, proposals),
           "heads": {}}
    names = list(per_head)
    for k, name in enumerate(names):
        grads = torch.autograd.grad(per_head[name], parameters, retain_graph=k + 1 < len(names))
        out["heads"][name] = summarize_direction(grads, parameters, proposals)
    del result, total, per_head, reference
    for p in parameters:
        p.requires_grad_(False)
    curve = []
    try:
        for alpha in (1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125):
            temporary_direction(proposals, alpha)
            with torch.no_grad():
                loss, heads = losses(model(x), targets)
                curve.append({"alpha": alpha, "shadow_loss": float(loss),
                              "heads": {name: float(v) for name, v in heads.items()}})
        if finite_difference is not None:
            values = []
            for sign in (1.0, -1.0):
                temporary_direction(proposals, sign * finite_difference)
                with torch.no_grad():
                    values.append(float(losses(model(x), targets)[0]))
            measured = (values[0] - values[1]) / (2 * finite_difference)
            expected = out["total"]["directional_derivative"]
            out["finite_difference"] = {"epsilon": finite_difference, "measured": measured,
                "autograd": expected, "absolute_error": abs(measured - expected)}
    finally:
        with torch.no_grad():
            for p in proposals:
                p.module.weight[:, p.start:p.end].copy_(p.original_weight)
                if p.original_bias is not None:
                    p.module.bias.copy_(p.original_bias)
    restored = all(torch.equal(p.module.weight[:, p.start:p.end], p.original_weight)
                   and (p.original_bias is None or torch.equal(p.module.bias, p.original_bias))
                   for p in proposals)
    if not restored:
        raise RuntimeError("Shadow restoration failed")
    out.update(candidate_curve=curve, shadow_restored_exactly=restored,
               any_tested_alpha_improves=any(v["shadow_loss"] < out["shadow_loss_before"] for v in curve))
    return out


def qualify():
    torch.manual_seed(49878)
    cfg = HCSNConfig(width=8, layers=3, input_dim=4,
        heads={"drive": {"dim": 2, "kind": "mse"},
               "prediction": {"dim": 2, "kind": "mse"},
               "value": {"dim": 1, "kind": "mse"}}, scan_mode="parallel")
    model = HCSNStem(cfg, dtype=torch.float64)
    trainer = WeightSpaceTrainer(model, EditConfig(column_block=4, fit_tokens=32, blocks_per_step=1))
    x = torch.randn(2, 5, 4, dtype=torch.float64) * 0.2
    next_mask = torch.ones((2, 5), dtype=torch.bool)
    next_mask[:, -1] = False
    value_mask = torch.zeros_like(next_mask)
    value_mask[:, -1] = True
    targets = {"drive": HeadTarget(x[..., :2], mask=torch.ones_like(next_mask), weight=0.15),
               "prediction": HeadTarget(torch.roll(x[..., :2], -1, dims=1), mask=next_mask),
               "value": HeadTarget(x[..., :1] * 0.1, mask=value_mask)}
    before = {k: v.clone() for k, v in model.state_dict().items()}
    rows = [probe(model, trainer, x, targets, i, finite_difference=1e-5) for i in range(3)]
    unchanged = all(torch.equal(v, model.state_dict()[k]) for k, v in before.items())
    checked = all(r["finite_difference"]["absolute_error"] < 1e-7 for r in rows)
    return {"schema": "hepta.hcsn.credit-direction-qualification.v1",
            "qualification_only_synthetic": True, "target_scale": False,
            "parameters": sum(p.numel() for p in model.parameters()), "all_weights_restored": unchanged,
            "finite_difference_passed": checked, "passed": unchanged and checked,
            "training_updates": 0, "rows": rows}


def run(args):
    parent = Path(args.checkpoint)
    with parent.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
        if h.hexdigest() != args.expected_sha256:
            raise ValueError("Parent checkpoint identity mismatch")
        f.seek(0)
        saved = torch.load(f, map_location="cpu", weights_only=True)
    source = Path(__file__).resolve().parent
    for name, expected in saved["contract"]["source_hashes"].items():
        if digest_file(source / name) != expected:
            raise ValueError("Frozen source mismatch: " + name)
    if digest_file(args.dataset) != saved["contract"]["dataset_sha256"]:
        raise ValueError("Dataset identity mismatch")
    norm = saved["normalization"]
    with np.load(args.dataset, allow_pickle=False) as z:
        train = z["train_indices"]
        vm = z["value_mask"][train]
        pools = [train[~vm.any(axis=1)], train[vm.any(axis=1)]]
        if min(map(len, pools)) < args.batches:
            raise ValueError("Insufficient train-only records")
        pairs = [[int(pool[pos]) for pool, pos in zip(pools, positions)]
                 for positions in zip(*(np.linspace(0, len(pool) - 1, args.batches, dtype=int) for pool in pools))]
        samples = []
        for ids in pairs:
            raw = z["events_raw"][ids].astype(np.float64)
            mean, std = np.array(norm["feature_mean"]), np.array(norm["feature_std"])
            normalized = (raw - mean) / std
            targets = {"drive": normalized[..., :4],
                "prediction": (z["next_observation_raw"][ids] - mean[:4]) / std[:4],
                "value": (z["value_usd"][ids] - norm["value_mean_usd"]) / norm["value_std_usd"]}
            masks = {"drive": np.ones(raw.shape[:2], dtype=bool),
                "prediction": z["next_observation_mask"][ids], "value": z["value_mask"][ids]}
            samples.append((ids, np.clip(normalized, -8, 8), targets, masks))
    model = HCSNStem(HCSNConfig(**saved["config"]), device="meta")
    model.load_state_dict({k: v.float() for k, v in saved["model"].items()}, assign=True, strict=True)
    model = model.to(args.device).eval()
    trainer = WeightSpaceTrainer(model, EditConfig(**saved["contract"]["edit_config"]))
    trainer.load_state_dict(saved["trainer"])
    layers = sorted({0, len(model.blocks) // 2, len(model.blocks) - 1})
    rows = []
    start = time.perf_counter()
    for batch_number, (ids, raw, targets, masks) in enumerate(samples):
        x = torch.as_tensor(raw, dtype=torch.float32, device=args.device)
        tt = {name: HeadTarget(torch.as_tensor(value, dtype=torch.float32, device=args.device),
                mask=torch.as_tensor(masks[name], device=args.device), weight=0.15 if name == "drive" else 1.0,
                provenance="frozen training partition only") for name, value in targets.items()}
        for layer in layers:
            row = probe(model, trainer, x, tt, layer)
            row["batch_number"] = batch_number
            rows.append(row)
            print(json.dumps({"event": "probe", "batch": batch_number, "layer": layer,
                              "descent": row["total"]["is_first_order_descent"],
                              "cosine": row["total"]["cosine_to_negative_gradient"]}), flush=True)
    if digest_file(parent) != args.expected_sha256:
        raise RuntimeError("Parent file changed during read-only review")
    return {"schema": "hepta.hcsn.credit-direction-review.v1", "training_updates": 0,
        "checkpoint_sha256": args.expected_sha256, "dataset_sha256": saved["contract"]["dataset_sha256"],
        "source_hashes": saved["contract"]["source_hashes"], "diagnostic_sha256": digest_file(__file__),
        "source_training_steps": saved["trainer"]["steps"], "model_parameters": sum(p.numel() for p in model.parameters()),
        "device": args.device, "torch": torch.__version__, "parameter_dtype": "float32 shadow",
        "source_parameter_dtypes": sorted({str(v.dtype) for v in saved["model"].values()}),
        "scope": "isolated body proposals; global loss gradient used only for diagnosis, not training",
        "development_or_test_labels_used": False, "sample_selection": "equally spaced TRAIN-only observation/terminal pools",
        "sample_row_indices": pairs, "layers": layers, "seconds": time.perf_counter() - start,
        "descent_proposals": sum(r["total"]["is_first_order_descent"] for r in rows),
        "proposals_with_improving_tested_alpha": sum(r["any_tested_alpha_improves"] for r in rows),
        "total_proposals": len(rows), "parent_file_unchanged": True, "rows": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--qualification", action="store_true")
    p.add_argument("--checkpoint")
    p.add_argument("--expected-sha256")
    p.add_argument("--dataset")
    p.add_argument("--device", default="cpu")
    p.add_argument("--batches", type=int, default=4)
    p.add_argument("--cpu-threads", type=int, default=2)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if not args.qualification and not all((args.checkpoint, args.expected_sha256, args.dataset)):
        p.error("checkpoint, expected-sha256 and dataset are required")
    if args.batches < 1 or args.cpu_threads < 1:
        p.error("batches and cpu-threads must be positive")
    out = Path(args.output)
    if out.exists():
        p.error("output already exists")
    torch.set_num_threads(args.cpu_threads)
    torch.backends.cuda.matmul.allow_tf32 = False
    result = qualify() if args.qualification else run(args)
    result["diagnostic_sha256"] = digest_file(__file__)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"output": str(out), "training_updates": 0, "passed": result.get("passed")}), flush=True)
    if args.qualification and not result["passed"]:
        raise SystemExit(1)
