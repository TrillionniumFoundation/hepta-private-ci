"""Frozen selection grid, matched proper-loss BP, and analytic amplitude edits."""
import time

import numpy as np
import torch

from probability import ProbabilityRidge, amplitude_edit, select_validation
from support import evaluate, save_field


def direct_grid(seed, caches, legacy_field, output, protocol):
    method = protocol["method"]
    began = time.perf_counter()
    solver = ProbabilityRidge(*caches["train"], rcond=method["zero_ridge_rcond"])
    cost = dict(shared_svd_seconds=time.perf_counter()-began, field_seconds=0.,
                validation_seconds=0., amplitude_oracle_seconds=0., serialization_seconds=0.)
    fields, candidates, field_receipts = [], [], []
    oracle = {}
    for ridge in method["ridge_grid"]:
        began = time.perf_counter()
        field, diagnostics = solver.field(ridge)
        cost["field_seconds"] += time.perf_counter()-began
        fields.append(field)
        if ridge == 0:
            began = time.perf_counter()
            edited = amplitude_edit(legacy_field)
            for split in ("train", "validation"):
                error = float(np.max(np.abs(caches[split][0]@(field-edited).T)))
                oracle[split] = dict(max_raw_score_error=error, bound=2e-10, passed=error <= 2e-10)
            oracle["centered_feature_rank"] = diagnostics["centered_rank"]
            oracle["full_retained_rank"] = diagnostics["centered_rank"] == caches["train"][0].shape[1]-1
            if not oracle["full_retained_rank"] or not all(oracle[s]["passed"] for s in ("train", "validation")):
                raise ArithmeticError("frozen actual-data amplitude oracle failed")
            cost["amplitude_oracle_seconds"] = time.perf_counter()-began
        receipt = save_field(output, f"candidate_{seed}_{len(fields)-1}", field)
        cost["serialization_seconds"] += receipt["serialization_seconds"]
        field_receipts.append(dict(ridge=ridge, diagnostics=diagnostics, checkpoint=receipt))
        for alpha in method["smoothing_grid"]:
            began = time.perf_counter()
            metrics = evaluate(field, caches["validation"], alpha, ridge=ridge)
            elapsed = time.perf_counter()-began
            cost["validation_seconds"] += elapsed
            candidates.append(dict(field_index=len(fields)-1, ridge=ridge, alpha=alpha,
                                   validation=metrics, validation_seconds=elapsed))
    return fields, candidates, dict(cost=cost, fields=field_receipts, amplitude_oracle=oracle)


def run_bp(seed, criterion, candidate, caches, protocol):
    method = protocol["method"]
    began = time.perf_counter()
    hidden = torch.from_numpy(caches["train"][0]).reshape(512, 32, -1)
    labels = torch.from_numpy(caches["train"][1]).reshape(512, 32)
    prior = torch.bincount(labels.reshape(-1), minlength=256).double()/labels.numel()
    parameter = torch.nn.Parameter(torch.zeros((256, hidden.shape[-1]), dtype=torch.float64))
    with torch.no_grad():
        parameter[:, -1].copy_(prior)
    optimizer = torch.optim.Adam([parameter], lr=method["bp_lr"])
    cost = dict(initialization_optimizer_seconds=time.perf_counter()-began,
                updates_seconds=0., validation_seconds=0.)
    history = []

    def validate(step):
        started = time.perf_counter()
        metric = evaluate(parameter.detach().numpy(), caches["validation"], candidate["alpha"],
                          ridge=candidate["ridge"])
        cost["validation_seconds"] += time.perf_counter()-started
        history.append(dict(step=step, validation=metric))
        return metric[criterion]

    best_score, best_step = validate(0), 0
    selected = parameter.detach().numpy().copy()
    first_gradient = None
    rng = np.random.default_rng(seed+method["bp_window_order_seed_offset"])
    for step in range(1, method["bp_steps"]+1):
        began = time.perf_counter()
        indices = rng.integers(512, size=method["bp_batch_windows"])
        y = labels[indices]
        scores = hidden[indices]@parameter.T
        raw = (scores.square().sum(-1)-2*scores.gather(-1, y[..., None]).squeeze(-1)+1).mean()
        loss = raw+candidate["ridge"]*parameter[:, :-1].square().sum()
        if not torch.isfinite(loss):
            raise FloatingPointError("nonfinite matched Brier training loss")
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        if first_gradient is None:
            flat_hidden = hidden[indices].reshape(-1, hidden.shape[-1])
            residual = scores.detach().reshape(-1, 256)-torch.nn.functional.one_hot(y.reshape(-1), 256)
            oracle = 2*residual.T@flat_hidden/len(flat_hidden)
            oracle[:, :-1] += 2*candidate["ridge"]*parameter.detach()[:, :-1]
            error = float(torch.max(torch.abs(parameter.grad-oracle)))
            first_gradient = dict(finite=bool(torch.isfinite(parameter.grad).all()),
                squared_l2=float(parameter.grad.square().sum()),
                independent_gradient_max_error=error, bound=2e-12, oracle_passed=error <= 2e-12)
            if not first_gradient["oracle_passed"]:
                raise ArithmeticError("matched BP gradient differs from independent quadratic oracle")
        torch.nn.utils.clip_grad_norm_([parameter], method["bp_gradient_clip"], error_if_nonfinite=True)
        optimizer.step()
        cost["updates_seconds"] += time.perf_counter()-began
        if step in method["validation_steps"]:
            score = validate(step)
            if score < best_score:
                best_score, best_step = score, step
                selected = parameter.detach().numpy().copy()
    final = parameter.detach().numpy().copy()
    return selected, final, dict(selected_step=best_step, validation_history=history,
        cost=cost, first_update_gradient=first_gradient,
        optimizer_target_exposures=method["bp_steps"]*method["bp_batch_windows"]*32,
        optimized_objective="mean summed raw probability squared loss + ridge*nonbias norm squared")


def edit_selected(legacy_field, caches, protocol):
    began = time.perf_counter()
    field = amplitude_edit(legacy_field)
    cost = dict(analytic_edit_seconds=time.perf_counter()-began, validation_seconds=0.)
    candidates = []
    for alpha in protocol["method"]["smoothing_grid"]:
        began = time.perf_counter()
        metric = evaluate(field, caches["validation"], alpha)
        elapsed = time.perf_counter()-began
        cost["validation_seconds"] += elapsed
        candidates.append(dict(alpha=alpha, validation=metric, validation_seconds=elapsed))
    chosen = select_validation(candidates, "nll_nats_per_byte")
    return field, candidates[chosen], dict(cost=cost, candidates=candidates, selected_index=chosen,
                                           optimizer_target_exposures=0)
