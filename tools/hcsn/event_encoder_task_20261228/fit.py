"""Fixed-budget fit loops; a caller journals every validation candidate."""
import json
import time
import torch
from .headfit import prepare_ridge, install_ridge
from .shared import synchronize, forward_batches, readout_batches


def optimize(model, x, y, xv, protocol, report, arrays, candidate, device):
    arm, seed = report["arm"], report["seed"]
    cached = arm in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge")
    if cached:
        phase = time.perf_counter()
        features = forward_batches(model, x, features=True)
        features_v = forward_batches(model, xv, features=True)
        synchronize(device)
        report["timings"]["feature_extraction"] = time.perf_counter() - phase
        report["feature_shapes"] = [list(features.shape), list(features_v.shape)]
    if arm.endswith("ridge"):
        phase = time.perf_counter()
        prepared = prepare_ridge(features, y)
        report["ridge_preparation"] = {k: v for k, v in prepared.items() if k not in ("mean", "scale", "gram", "rhs")}
        arrays["ridge_feature_mean"], arrays["ridge_feature_scale"] = prepared["mean"], prepared["scale"]
        report["timings"]["ridge_preparation"] = time.perf_counter() - phase
        for index, regularization in enumerate(protocol["ridge_lambdas"]):
            phase = time.perf_counter()
            report["active_ridge_candidate"] = {"index": index, "lambda": regularization}
            details = install_ridge(model, prepared, regularization, report)
            synchronize(device)
            details["fit_seconds"] = time.perf_counter() - phase
            phase = time.perf_counter()
            logits = readout_batches(model, features_v)
            synchronize(device)
            details["validation_forward_seconds"] = time.perf_counter() - phase
            candidate(index, logits, details)
        return
    opt = protocol["optimizer"]
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                                  lr=opt["learning_rate"], weight_decay=opt["weight_decay"])
    generator = torch.Generator().manual_seed(10000 + seed)
    for epoch in range(opt["epochs"]):
        model.train()
        order = torch.randperm(len(x), generator=generator).to(device)
        phase = time.perf_counter()
        accumulated, largest_gradient = 0., 0.
        for begin in range(0, len(x), opt["batch_size"]):
            index = order[begin:begin + opt["batch_size"]]
            report["active_batch"] = {"epoch": epoch, "offset": begin}
            optimizer.zero_grad(set_to_none=True)
            logits = model.head(features[index]) if cached else model(x[index])
            loss = torch.nn.functional.cross_entropy(logits, y[index])
            if not bool(torch.isfinite(loss)):
                raise ArithmeticError("nonfinite training loss")
            loss.backward()
            report["readout_backward_steps"] += 1
            report["body_backward_steps"] += int(not cached)
            norm = torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],
                                                 opt["gradient_norm_cap"], error_if_nonfinite=True)
            largest_gradient = max(largest_gradient, float(norm))
            report["optimizer_attempts"] += 1
            optimizer.step()
            report["optimizer_steps"] += 1
            accumulated += float(loss.detach()) * len(index)
        synchronize(device)
        elapsed = time.perf_counter() - phase
        phase = time.perf_counter()
        if cached:
            model.eval()
            logits = readout_batches(model, features_v)
        else:
            logits = forward_batches(model, xv)
        synchronize(device)
        candidate(epoch, logits, {"epoch": epoch + 1, "fit_seconds": elapsed,
                  "validation_forward_seconds": time.perf_counter() - phase,
                  "online_training_cross_entropy": accumulated / len(x),
                  "maximum_preclip_gradient_norm": largest_gradient,
                  "cumulative_optimizer_steps": report["optimizer_steps"]})
        print(json.dumps({"arm": arm, "seed": seed, "epoch": epoch + 1,
                          "validation": report["candidates"][-1]["validation"]["accuracy"],
                          "fit_seconds": elapsed}), flush=True)
