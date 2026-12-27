"""Local target construction and weight-space updates for the HCSN stem.

This is an experimental from-scratch learner, not a factual-editing guarantee.
It uses no autograd, backward pass, cross-block error chain, or BPTT.  The
readout CE/MSE derivatives are explicit *local* supervision.  Each selected
block receives its own prediction target through the shared learned heads.
Drive/time targets use one-step finite differences with the incoming renewal
state held fixed.  The conditional local surrogate is not a gradient of the
whole recurrent trajectory.  Acceptance is checked by a real full forward.

All dense body matrices are edited, by rotating column blocks.  A column-block
optimizer does not change the model matrices into block-diagonal matrices.
Targets and features change during training, so this implementation recomputes
chunk statistics; it does not falsely claim global cumulative-RLS equivalence.
"""

from __future__ import annotations

import dataclasses
import math
import time
from collections.abc import Callable, Iterable, Mapping
from typing import Any

import torch
from torch import Tensor, nn


@dataclasses.dataclass
class HeadTarget:
    values: Tensor
    kind: str = "mse"
    mask: Tensor | None = None
    weight: float = 1.0
    scale: float | Tensor = 1.0
    provenance: str = "caller_supplied"


@dataclasses.dataclass
class EditConfig:
    ridge: float = 1e-2
    column_block: int = 128
    fit_tokens: int = 256
    blocks_per_step: int = 1
    head_target_step: float = 0.2
    body_target_step: float = 0.04
    input_target_step: float = 0.01
    output_share: float = 0.5
    sensitivity_damping: float = 1e-3
    feedback_damping: float = 1e-2
    finite_difference: float = 2e-3
    max_preact_step: float = 0.25
    max_hidden_relative_step: float = 0.1
    max_relative_weight_update: float = 0.10
    max_backtracks: int = 5
    min_improvement: float = 1e-8
    scan_mode: str | None = None
    update_heads: bool = True
    update_body: bool = True
    update_input: bool = True
    audit_head_body: bool = False
    sync_timing: bool = False

    def validate(self) -> None:
        for name in ("ridge", "sensitivity_damping", "feedback_damping", "finite_difference"):
            if not math.isfinite(float(getattr(self, name))) or getattr(self, name) <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if min(self.column_block, self.fit_tokens, self.blocks_per_step) < 1:
            raise ValueError("column_block, fit_tokens and blocks_per_step must be positive")
        if not 0 <= self.output_share <= 1:
            raise ValueError("output_share must be in [0,1]")
        if self.max_backtracks < 0:
            raise ValueError("max_backtracks must be nonnegative")
        for name in ("head_target_step", "body_target_step", "input_target_step", "max_preact_step", "max_hidden_relative_step", "max_relative_weight_update", "min_improvement"):
            if not math.isfinite(float(getattr(self, name))) or getattr(self, name) < 0:
                raise ValueError(f"{name} must be finite and nonnegative")


def _clock(sync: bool, device: torch.device) -> float:
    if sync and device.type == "cuda":
        torch.cuda.synchronize(device)
    return time.perf_counter()


def _rms(x: Tensor) -> Tensor:
    return x.float().square().mean().sqrt()


def _head_modules(model: nn.Module) -> dict[str, nn.Linear]:
    if hasattr(model, "heads"):
        return dict(model.heads.items())
    if hasattr(model, "lm_head"):
        return {"language": model.lm_head}
    raise ValueError("model must expose heads: ModuleDict or lm_head")


def _canonical_targets(targets: Tensor | Mapping[str, Any], heads: Mapping[str, nn.Linear]) -> dict[str, HeadTarget]:
    if isinstance(targets, Tensor):
        if len(heads) != 1:
            raise ValueError("Tensor targets require a single head")
        targets = {next(iter(heads)): HeadTarget(targets, kind="ce")}
    result = {}
    for name, target in targets.items():
        if name not in heads:
            raise KeyError(f"unknown target head {name!r}")
        if isinstance(target, HeadTarget):
            item = target
        elif isinstance(target, Tensor):
            item = HeadTarget(target)
        elif isinstance(target, Mapping):
            item = HeadTarget(**target)
        else:
            raise TypeError(f"unsupported target type for {name}")
        if item.kind not in ("ce", "mse"):
            raise ValueError("head kind must be ce or mse")
        if not math.isfinite(item.weight) or item.weight < 0:
            raise ValueError("head weight must be finite and nonnegative")
        if item.weight > 0:
            result[name] = item
    if not result:
        raise ValueError("at least one positive-weight target is required")
    return result


def _head_signal(prediction: Tensor, target: HeadTarget) -> tuple[Tensor, Tensor, Tensor, int]:
    """Return scalar mean loss, negative local derivative, row validity, count.

    Masked future labels may be absent.  Non-finite *active* targets fail closed.
    The returned signal is -R*d(loss)/d(prediction), where R is the number
    of active rows.  The subsequent ridge objective averages over its rows.
    MSE averages active components globally, including when rows have unequal
    numbers of observed target components.
    """
    p = prediction.float()
    shape = p.shape[:-1]
    y = target.values.to(p.device)
    if target.kind == "ce":
        if y.shape != shape:
            raise ValueError(f"CE target shape {tuple(y.shape)} != {tuple(shape)}")
        valid = torch.ones(shape, device=p.device, dtype=torch.bool)
        if target.mask is not None:
            mask = target.mask.to(p.device)
            if mask.shape != shape:
                raise ValueError("CE mask must have the target shape")
            valid &= mask.bool()
        valid &= y != -100
        active_y = y[valid]
        if active_y.numel() and (not torch.isfinite(active_y.float()).all() or (active_y < 0).any() or (active_y >= p.shape[-1]).any()):
            raise ValueError("active CE label is outside the vocabulary")
        if active_y.is_floating_point() and not torch.equal(active_y, active_y.floor()):
            raise ValueError("active CE labels must be integers")
        safe_y = torch.where(valid, y, torch.zeros_like(y)).long()
        logp = p.log_softmax(-1)
        losses = -logp.gather(-1, safe_y.unsqueeze(-1)).squeeze(-1)
        count = int(valid.sum().item())
        loss = losses[valid].mean() if count else p.new_zeros(())
        signal = -logp.exp()
        signal.scatter_add_(-1, safe_y.unsqueeze(-1), torch.ones_like(safe_y, dtype=p.dtype).unsqueeze(-1))
        signal *= valid.unsqueeze(-1)
        return loss, signal, valid, count
    if y.shape != p.shape:
        raise ValueError(f"MSE target shape {tuple(y.shape)} != {tuple(p.shape)}")
    mask = torch.ones_like(p, dtype=torch.bool)
    if target.mask is not None:
        supplied = target.mask.to(p.device).bool()
        if supplied.shape == shape:
            supplied = supplied.unsqueeze(-1)
        try:
            mask &= torch.broadcast_to(supplied, p.shape)
        except RuntimeError as exc:
            raise ValueError("MSE mask must match rows or components") from exc
    if not torch.isfinite(y.float()[mask]).all():
        raise ValueError("active MSE target is non-finite")
    sigma = torch.as_tensor(target.scale, device=p.device, dtype=torch.float32)
    if not torch.isfinite(sigma).all() or (sigma <= 0).any():
        raise ValueError("target scales must be finite and strictly positive")
    safe_y = torch.where(mask, y.float(), p)
    residual = safe_y - p
    scaled = residual / sigma
    count = int(mask.sum().item())
    loss = (0.5 * scaled.square())[mask].mean() if count else p.new_zeros(())
    active_rows = mask.any(-1)
    row_count = int(active_rows.sum().item())
    signal = residual / sigma.square() * (row_count / max(count, 1))
    signal *= mask
    return loss, signal, active_rows, count


def objective(hidden: Tensor, heads: Mapping[str, nn.Linear], targets: Mapping[str, HeadTarget]) -> tuple[Tensor, dict[str, dict[str, Any]]]:
    total = hidden.new_zeros((), dtype=torch.float32)
    details = {}
    active_weight = 0.0
    for name, target in targets.items():
        head = heads[name]
        prediction = torch.nn.functional.linear(hidden.to(head.weight.dtype), head.weight, head.bias)
        loss, _, _, count = _head_signal(prediction, target)
        details[name] = {"loss": float(loss.item()), "active_components": count, "kind": target.kind, "weight": target.weight, "provenance": target.provenance}
        if count:
            total = total + target.weight * loss
            active_weight += target.weight
    if active_weight == 0:
        raise ValueError("all target masks are empty")
    return total / active_weight, details


@dataclasses.dataclass
class _LinearProposal:
    name: str
    module: nn.Linear
    start: int
    end: int
    original_weight: Tensor
    original_bias: Tensor | None
    delta_weight: Tensor
    delta_bias: Tensor | None
    solve_info: dict[str, Any]
    role: str

    @torch.no_grad()
    def apply(self, alpha: float) -> None:
        self.module.weight[:, self.start:self.end].copy_((self.original_weight.float() + alpha * self.delta_weight).to(self.module.weight.dtype))
        if self.original_bias is not None:
            self.module.bias.copy_((self.original_bias.float() + alpha * self.delta_bias).to(self.module.bias.dtype))

    @torch.no_grad()
    def restore(self) -> None:
        self.module.weight[:, self.start:self.end].copy_(self.original_weight)
        if self.original_bias is not None:
            self.module.bias.copy_(self.original_bias)


@dataclasses.dataclass
class _EmbeddingProposal:
    name: str
    module: nn.Embedding
    rows: Tensor
    original_weight: Tensor
    delta_weight: Tensor
    role: str = "input"

    @torch.no_grad()
    def apply(self, alpha: float) -> None:
        self.module.weight[self.rows] = (self.original_weight.float() + alpha * self.delta_weight).to(self.module.weight.dtype)

    @torch.no_grad()
    def restore(self) -> None:
        self.module.weight[self.rows] = self.original_weight


class WeightSpaceTrainer:
    """Training interface for event stems and optional language qualification.

    step(inputs, {'belief': HeadTarget(..., kind='mse', mask=...), ...})
    step(token_ids, next_token_ids)  # language wrapper with one CE head

    One step may edit only a rotating subset of blocks and input columns.
    Coverage records distinguish scheduled columns from actual nonzero edits.
    """

    def __init__(self, model: nn.Module, config: EditConfig | None = None, heads: Mapping[str, nn.Linear] | None = None):
        self.model = model
        self.config = config or EditConfig()
        self.config.validate()
        self.heads = dict(heads) if heads is not None else _head_modules(model)
        self.model.eval()
        for parameter in self.model.parameters():
            parameter.requires_grad_(False)
        self.steps = 0
        self.accepted_steps = 0
        self.module_visits: dict[str, int] = {}
        self.attempted_columns: dict[str, set[int]] = {}
        self.updated_columns: dict[str, set[int]] = {}
        self.updated_bias_indices: dict[str, set[int]] = {}
        self.attempted_embedding_rows: dict[str, set[int]] = {}
        self.updated_embedding_rows: dict[str, set[int]] = {}
        self.nonzero_update_totals: dict[str, int] = {}
        self.weight_update_totals: dict[str, int] = {}
        self.bias_update_totals: dict[str, int] = {}
        self._solve_seconds = 0.0
        self._source_target_conflicts: dict[str, float] = {}

    def _forward(self, inputs: Tensor, active: list[int] | None = None) -> dict[str, Any]:
        kwargs = {"return_edit_cache": active is not None}
        if active is not None:
            kwargs["cache_blocks"] = active
        if self.config.scan_mode is not None:
            kwargs["scan_mode"] = self.config.scan_mode
        if hasattr(self.model, "lm_head") and not hasattr(self.model, "heads"):
            kwargs["return_logits"] = False
        return self.model(inputs, **kwargs)

    def _rows(self, valid: Tensor) -> Tensor:
        rows = valid.reshape(-1).nonzero(as_tuple=False).flatten()
        if rows.numel() > self.config.fit_tokens:
            offset = self.steps % max(1, int(rows.numel() // self.config.fit_tokens))
            positions = torch.linspace(0, rows.numel() - 1, self.config.fit_tokens, device=rows.device).long()
            rows = rows[(positions + offset).clamp_max(rows.numel() - 1)]
        return rows

    def _signals(self, hidden: Tensor, targets: Mapping[str, HeadTarget], step_size: float) -> tuple[Tensor, Tensor, dict[str, float]]:
        delta = torch.zeros_like(hidden, dtype=torch.float32)
        valid = torch.zeros(hidden.shape[:-1], device=hidden.device, dtype=torch.bool)
        pieces = {}
        row_counts = {}
        weight_sum = 0.0
        for name, target in targets.items():
            head = self.heads[name]
            prediction = torch.nn.functional.linear(hidden.to(head.weight.dtype), head.weight, head.bias)
            _, signal, row_valid, count = _head_signal(prediction, target)
            if not count:
                continue
            piece = signal @ head.weight.float()
            pieces[name] = piece
            row_counts[name] = int(row_valid.sum().item())
            valid |= row_valid
            weight_sum += target.weight
        if weight_sum == 0:
            raise ValueError("all target masks are empty")
        union_rows = int(valid.sum().item())
        for name, piece in pieces.items():
            # Different heads may observe different rows. Convert each head's
            # per-active-row signal to the common union-row objective scale.
            delta += targets[name].weight * (union_rows / row_counts[name]) * piece
        delta *= step_size / weight_sum
        limit = self.config.max_hidden_relative_step * (1.0 + hidden.float().norm(dim=-1, keepdim=True))
        delta *= (limit / delta.norm(dim=-1, keepdim=True).clamp_min(1e-12)).clamp_max(1.0)
        conflicts = {}
        names = list(pieces)
        for i, a in enumerate(names):
            for b in names[i+1:]:
                va, vb = pieces[a].flatten(), pieces[b].flatten()
                cosine = (va @ vb) / (va.norm() * vb.norm()).clamp_min(1e-20)
                conflicts[f"{a}|{b}"] = float(cosine.item())
        return delta, valid, conflicts

    def _linear_proposal(self, name: str, module: nn.Linear, x: Tensor, dy: Tensor, valid: Tensor, role: str) -> _LinearProposal | None:
        rows = self._rows(valid)
        if rows.numel() == 0:
            return None
        x = x.reshape(-1, x.shape[-1])[rows].float()
        dy = dy.reshape(-1, dy.shape[-1])[rows].float()
        if not torch.isfinite(x).all() or not torch.isfinite(dy).all():
            raise ValueError(f"non-finite local regression data for {name}")
        nin = module.in_features
        blocks = math.ceil(nin / self.config.column_block)
        visit = self.module_visits.get(name, 0)
        start = (visit % blocks) * self.config.column_block
        end = min(start + self.config.column_block, nin)
        keys = x[:, start:end]
        if module.bias is not None:
            keys = torch.cat([keys, keys.new_ones((keys.shape[0], 1))], dim=1)
        t0 = _clock(self.config.sync_timing, keys.device)
        covariance = keys.T @ keys / keys.shape[0]
        rhs = keys.T @ dy / keys.shape[0]
        regularizer = torch.eye(keys.shape[1], device=keys.device, dtype=keys.dtype) * self.config.ridge
        if module.bias is not None:
            regularizer[-1, -1] = self.config.ridge * 0.01
        gram = covariance + regularizer
        factor, info = torch.linalg.cholesky_ex(gram)
        if int(info.item()) == 0:
            solution = torch.cholesky_solve(rhs, factor)
            solver = "cholesky"
        else:
            solution = torch.linalg.lstsq(gram, rhs).solution
            solver = "lstsq_fallback"
        elapsed = _clock(self.config.sync_timing, keys.device) - t0
        self._solve_seconds += elapsed
        if not torch.isfinite(solution).all():
            raise ValueError(f"non-finite ridge solution for {name}")
        dw = solution[:end-start].T.contiguous()
        db = solution[-1].contiguous() if module.bias is not None else None
        original_weight = module.weight[:, start:end].detach().clone()
        original_bias = module.bias.detach().clone() if module.bias is not None else None
        norm = dw.norm()
        if db is not None:
            norm = (norm.square() + db.norm().square()).sqrt()
        base_norm = original_weight.float().norm().clamp_min(1e-4)
        cap = self.config.max_relative_weight_update * base_norm
        shrink = min(1.0, float((cap / norm.clamp_min(1e-12)).item()))
        dw *= shrink
        if db is not None:
            db *= shrink
        fit_residual = keys @ torch.cat([dw.T, db.unsqueeze(0)], dim=0) - dy if db is not None else keys @ dw.T - dy
        solve_info = {"solver": solver, "rows": int(rows.numel()), "column_start": start, "column_end": end, "input_dim": nin, "output_dim": module.out_features, "ridge": self.config.ridge, "shrink": shrink, "delta_norm": float(norm.item()) * shrink, "target_rms": float(_rms(dy).item()), "fit_residual_rms": float(_rms(fit_residual).item()), "solve_seconds": elapsed, "nonzero_delta_entries": int(torch.count_nonzero(dw).item()) + (int(torch.count_nonzero(db).item()) if db is not None else 0)}
        return _LinearProposal(name, module, start, end, original_weight, original_bias, dw, db, solve_info, role)

    def _body_proposals(self, index: int, cache: Mapping[str, Tensor], targets: Mapping[str, HeadTarget]) -> list[_LinearProposal]:
        block = self.model.blocks[index]
        hidden_delta, valid, conflicts = self._signals(cache["output"], targets, self.config.body_target_step)
        self._source_target_conflicts.update({f"block{index}:{k}": v for k, v in conflicts.items()})
        scale = float(block.residual_scale)
        if scale <= 0:
            raise ValueError("block residual_scale must be positive")
        proposals = []
        out_delta = hidden_delta * self.config.output_share / scale
        proposal = self._linear_proposal(f"blocks.{index}.out", block.out, cache["mix"], out_delta, valid, "body")
        if proposal is not None:
            proposals.append(proposal)
        # Normalized transpose feedback is a local target heuristic, not a
        # claimed exact inverse of the output map or global BP direction.
        wout = block.out.weight.float()
        feedback_norm = wout.square().sum() / wout.shape[0] + self.config.feedback_damping
        mix_delta = ((hidden_delta * (1.0 - self.config.output_share) / scale) @ wout) / feedback_norm
        pre_drive = cache["drive_pre"].float()
        pre_time = cache["time_pre"].float()
        previous_b = cache["previous_b"].float()
        previous_ready = cache["previous_ready"].float()
        eps = self.config.finite_difference
        if not hasattr(block, "one_step_from_preact"):
            raise AttributeError("block.one_step_from_preact is required for conditional one-step sensitivities")
        bp = block.one_step_from_preact(pre_drive + eps, pre_time, previous_b, previous_ready)["b"]
        bm = block.one_step_from_preact(pre_drive - eps, pre_time, previous_b, previous_ready)["b"]
        tp = block.one_step_from_preact(pre_drive, pre_time + eps, previous_b, previous_ready)["b"]
        tm = block.one_step_from_preact(pre_drive, pre_time - eps, previous_b, previous_ready)["b"]
        gate = cache["gate"].float()
        boundary = cache["boundary"].float()
        drive_slope = 6.0 * gate * (bp.float() - bm.float()) / (2 * eps)
        time_slope = 6.0 * gate * (tp.float() - tm.float()) / (2 * eps)
        gate_slope = boundary * gate * (1 - gate)
        for name, slope in (("drive", drive_slope), ("time", time_slope), ("gate", gate_slope)):
            local_target = (mix_delta / 3.0) * slope / (slope.square() + self.config.sensitivity_damping)
            local_target = local_target.clamp(-self.config.max_preact_step, self.config.max_preact_step)
            proposal = self._linear_proposal(f"blocks.{index}.{name}", getattr(block, name), cache["normalized_input"], local_target, valid, "body")
            if proposal is not None:
                proposal.solve_info["mean_abs_local_sensitivity"] = float(slope.abs().mean().item())
                proposal.solve_info["target_construction"] = "conditional_one_step_damped_inverse" if name != "gate" else "sigmoid_damped_inverse"
                proposals.append(proposal)
        return proposals

    def _input_proposal(self, inputs: Tensor, cache: Mapping[str, Any], targets: Mapping[str, HeadTarget]) -> _LinearProposal | _EmbeddingProposal | None:
        initial_hidden = cache.get("embedding", cache.get("input_projection_output"))
        if initial_hidden is None:
            raise KeyError("cache needs embedding or input_projection_output")
        delta, valid, _ = self._signals(initial_hidden, targets, self.config.input_target_step)
        if hasattr(self.model, "input_projection"):
            return self._linear_proposal("input_projection", self.model.input_projection, inputs, delta, valid, "input")
        if hasattr(self.model, "embedding"):
            indices = inputs.reshape(-1)[valid.reshape(-1)].long()
            updates = delta.reshape(-1, delta.shape[-1])[valid.reshape(-1)]
            if indices.numel() == 0:
                return None
            rows, inverse, counts = indices.unique(return_inverse=True, return_counts=True)
            combined = updates.new_zeros((rows.numel(), updates.shape[-1]))
            combined.index_add_(0, inverse, updates)
            combined /= counts.unsqueeze(-1)
            original = self.model.embedding.weight[rows].detach().clone()
            limits = self.config.max_relative_weight_update * original.float().norm(dim=-1, keepdim=True).clamp_min(1e-4)
            combined *= (limits / combined.norm(dim=-1, keepdim=True).clamp_min(1e-12)).clamp_max(1)
            return _EmbeddingProposal("embedding", self.model.embedding, rows, original, combined)
        raise ValueError("model has no supported trainable input projection")

    @torch.no_grad()
    def step(self, inputs: Tensor, targets: Tensor | Mapping[str, Any], *,
             acceptance_guard: Callable[[nn.Module], tuple[bool, Mapping[str, Any]]] | None = None) -> dict[str, Any]:
        """Propose a local edit and apply an optional independent training-replay gate.

        The guard is a pure callable of the candidate model and returns
        ``(accepted, details)``. It must not mutate model weights or trainer
        state. It only runs after the current training objective improves.
        Rejection continues backtracking; exceptions restore the proposal's
        exact pre-edit weights before propagating. Held-out test/development
        labels must not be used by a guard participating in training.
        """
        targets = _canonical_targets(targets, self.heads)
        cfg = self.config
        device = next(self.model.parameters()).device
        if hasattr(self.model, "input_projection"):
            inputs = inputs.to(device=device, dtype=self.model.input_projection.weight.dtype)
        else:
            inputs = inputs.to(device)
        nblocks = len(self.model.blocks)
        active = sorted({(self.steps * cfg.blocks_per_step + j) % nblocks for j in range(min(cfg.blocks_per_step, nblocks))}) if cfg.update_body else []
        started = _clock(cfg.sync_timing, device)
        baseline = self._forward(inputs, active)
        loss_before, head_before = objective(baseline["hidden"], self.heads, targets)
        loss_before_float = float(loss_before.item())
        if not math.isfinite(loss_before_float):
            raise ValueError("baseline objective is non-finite")
        after_forward = _clock(cfg.sync_timing, device)
        self._solve_seconds = 0.0
        self._source_target_conflicts = {}
        proposals: list[_LinearProposal | _EmbeddingProposal] = []
        if cfg.update_heads:
            for name, target in targets.items():
                head = self.heads[name]
                prediction = torch.nn.functional.linear(baseline["hidden"].to(head.weight.dtype), head.weight, head.bias)
                _, signal, valid, count = _head_signal(prediction, target)
                if count:
                    proposal = self._linear_proposal(f"heads.{name}", head, baseline["hidden"], cfg.head_target_step * signal, valid, "head")
                    if proposal is not None:
                        proposals.append(proposal)
        block_caches = baseline["cache"]["blocks"]
        for index in active:
            block_cache = block_caches[index] if index in block_caches else block_caches[str(index)]
            proposals.extend(self._body_proposals(index, block_cache, targets))
        if cfg.update_input:
            proposal = self._input_proposal(inputs, baseline["cache"], targets)
            if proposal is not None:
                proposals.append(proposal)
        after_proposals = _clock(cfg.sync_timing, device)
        accepted = False
        accepted_alpha = 0.0
        candidate_losses = []
        candidate_guards = []
        guard_seconds = 0.0
        loss_after_float = loss_before_float
        head_after = head_before
        try:
            for attempt in range(cfg.max_backtracks + 1):
                alpha = 0.5 ** attempt
                for proposal in proposals:
                    proposal.apply(alpha)
                candidate = self._forward(inputs)
                candidate_loss, candidate_heads = objective(candidate["hidden"], self.heads, targets)
                value = float(candidate_loss.item())
                candidate_losses.append(value if math.isfinite(value) else None)
                candidate_guards.append(None)
                if math.isfinite(value) and value < loss_before_float - cfg.min_improvement:
                    if acceptance_guard is not None:
                        guard_started = _clock(cfg.sync_timing, device)
                        guard_result = acceptance_guard(self.model)
                        guard_seconds += _clock(cfg.sync_timing, device) - guard_started
                        if (not isinstance(guard_result, tuple) or len(guard_result) != 2
                                or not isinstance(guard_result[0], bool)
                                or not isinstance(guard_result[1], Mapping)):
                            raise TypeError("acceptance_guard must return (bool, details mapping)")
                        guard_ok, guard_details = guard_result
                        candidate_guards[-1] = {"accepted": guard_ok, "details": dict(guard_details)}
                        if not guard_ok:
                            continue
                    accepted = True
                    accepted_alpha = alpha
                    loss_after_float = value
                    head_after = candidate_heads
                    break
        except Exception:
            for proposal in proposals:
                proposal.restore()
            raise
        if not accepted:
            for proposal in proposals:
                proposal.restore()
        after_acceptance = _clock(cfg.sync_timing, device)
        role_audit = {}
        if accepted and cfg.audit_head_body:
            # Isolate actual changes through the full model, so a successful
            # head edit cannot be presented as evidence of a useful body edit.
            # This is an audit, not an additional acceptance criterion.
            try:
                for proposal in proposals:
                    proposal.restore()
                for role in ("head", "body", "input"):
                    selected = [p for p in proposals if p.role == role]
                    if not selected:
                        continue
                    for proposal in selected:
                        proposal.apply(accepted_alpha)
                    candidate = self._forward(inputs)
                    role_loss, _ = objective(candidate["hidden"], self.heads, targets)
                    value = float(role_loss.item())
                    role_audit[role] = {"objective": value if math.isfinite(value) else None,
                                        "improvement": loss_before_float - value if math.isfinite(value) else None}
                    for proposal in selected:
                        proposal.restore()
            except Exception:
                for proposal in proposals:
                    proposal.restore()
                raise
            else:
                for proposal in proposals:
                    proposal.apply(accepted_alpha)
        finished = _clock(cfg.sync_timing, device)
        changes = {}
        for proposal in proposals:
            if isinstance(proposal, _LinearProposal):
                actual_delta = proposal.module.weight[:, proposal.start:proposal.end].float() - proposal.original_weight.float()
                changed_weights = actual_delta != 0
                weight_count = int(changed_weights.sum().item())
                changed_columns = (changed_weights.any(dim=0).nonzero(as_tuple=False).flatten() + proposal.start).cpu().tolist()
                changed_bias = []
                if proposal.original_bias is not None:
                    changed_bias = (proposal.module.bias != proposal.original_bias).nonzero(as_tuple=False).flatten().cpu().tolist()
                bias_count = len(changed_bias)
                count = weight_count + bias_count
                changes[proposal.name] = {**proposal.solve_info, "actual_nonzero_changed_entries": count,
                    "actual_weight_changed_entries": weight_count, "actual_bias_changed_entries": bias_count,
                    "actual_changed_weight_columns": changed_columns, "role": proposal.role}
                # Advance visits on rejection too: otherwise one unsuitable
                # column block could permanently starve all later columns.
                self.module_visits[proposal.name] = self.module_visits.get(proposal.name, 0) + 1
                self.attempted_columns.setdefault(proposal.name, set()).update(range(proposal.start, proposal.end))
                if accepted and count:
                    if changed_columns:
                        self.updated_columns.setdefault(proposal.name, set()).update(changed_columns)
                    if changed_bias:
                        self.updated_bias_indices.setdefault(proposal.name, set()).update(changed_bias)
                    self.nonzero_update_totals[proposal.name] = self.nonzero_update_totals.get(proposal.name, 0) + count
                    self.weight_update_totals[proposal.name] = self.weight_update_totals.get(proposal.name, 0) + weight_count
                    self.bias_update_totals[proposal.name] = self.bias_update_totals.get(proposal.name, 0) + bias_count
            else:
                actual_delta = proposal.module.weight[proposal.rows].float() - proposal.original_weight.float()
                changed_weights = actual_delta != 0
                count = int(changed_weights.sum().item())
                actual_rows = proposal.rows[changed_weights.any(dim=-1)].cpu().tolist()
                changes[proposal.name] = {"role": proposal.role, "observed_rows": int(proposal.rows.numel()),
                    "actual_nonzero_changed_entries": count, "actual_weight_changed_entries": count,
                    "actual_bias_changed_entries": 0, "actual_changed_embedding_rows": actual_rows}
                self.attempted_embedding_rows.setdefault(proposal.name, set()).update(int(v) for v in proposal.rows.cpu().tolist())
                if accepted and count:
                    self.updated_embedding_rows.setdefault(proposal.name, set()).update(int(v) for v in actual_rows)
                    self.nonzero_update_totals[proposal.name] = self.nonzero_update_totals.get(proposal.name, 0) + count
                    self.weight_update_totals[proposal.name] = self.weight_update_totals.get(proposal.name, 0) + count
        self.steps += 1
        self.accepted_steps += int(accepted)
        return {"step": self.steps, "accepted": accepted, "alpha": accepted_alpha, "objective_before": loss_before_float, "objective_after": loss_after_float, "heads_before": head_before, "heads_after": head_after, "active_blocks": active, "candidate_objectives": candidate_losses, "candidate_guards": candidate_guards, "head_signal_cosines": self._source_target_conflicts, "isolated_role_audit": role_audit, "changes": changes, "timing_seconds": {"forward_and_objective": after_forward-started, "target_and_proposal_total": after_proposals-after_forward, "ridge_solve_subset": self._solve_seconds, "forward_acceptance": after_acceptance-after_proposals, "replay_guard_subset": guard_seconds, "isolated_role_audit": finished-after_acceptance, "total": finished-started}, "semantics": {"autograd": False, "cross_block_backprop": False, "bptt": False, "local_readout_derivatives": True, "renewal_sensitivity": "conditional one step; previous state fixed", "acceptance": "weighted training objective plus caller-supplied training-replay guard" if acceptance_guard is not None else "weighted training objective only; does not prove held-out or global NDU improvement", "guard_enabled": acceptance_guard is not None}}

    def state_dict(self) -> dict[str, Any]:
        return {"state_version": 2, "config": dataclasses.asdict(self.config), "steps": self.steps,
            "accepted_steps": self.accepted_steps, "module_visits": self.module_visits.copy(),
            "attempted_columns": {k: sorted(v) for k,v in self.attempted_columns.items()},
            "updated_columns": {k: sorted(v) for k,v in self.updated_columns.items()},
            "updated_bias_indices": {k: sorted(v) for k,v in self.updated_bias_indices.items()},
            "attempted_embedding_rows": {k: sorted(v) for k,v in self.attempted_embedding_rows.items()},
            "updated_embedding_rows": {k: sorted(v) for k,v in self.updated_embedding_rows.items()},
            "nonzero_update_totals_including_repeats": self.nonzero_update_totals.copy(),
            "weight_update_totals_including_repeats": self.weight_update_totals.copy(),
            "bias_update_totals_including_repeats": self.bias_update_totals.copy(),
            "unique_changed_parameter_elements": None,
            "coverage_semantics": "attempted columns are proposals; updated columns/rows contain at least one actual weight change; bias indices are separate; repeated write counts are not unique elements; final-vs-initial parameter differences must be measured from checkpoints"}

    def load_state_dict(self, state: Mapping[str, Any]) -> None:
        if state.get("state_version") != 2:
            raise ValueError("legacy trainer state has ambiguous column coverage; do not reinterpret it as actual changes")
        if dict(state["config"]) != dataclasses.asdict(self.config):
            raise ValueError("trainer configuration mismatch")
        self.steps = int(state["steps"])
        self.accepted_steps = int(state["accepted_steps"])
        self.module_visits = {k:int(v) for k,v in state["module_visits"].items()}
        self.attempted_columns = {k:set(v) for k,v in state["attempted_columns"].items()}
        self.updated_columns = {k:set(v) for k,v in state["updated_columns"].items()}
        self.updated_bias_indices = {k:set(v) for k,v in state["updated_bias_indices"].items()}
        self.attempted_embedding_rows = {k:set(v) for k,v in state["attempted_embedding_rows"].items()}
        self.updated_embedding_rows = {k:set(v) for k,v in state["updated_embedding_rows"].items()}
        self.nonzero_update_totals = {k:int(v) for k,v in state["nonzero_update_totals_including_repeats"].items()}
        self.weight_update_totals = {k:int(v) for k,v in state["weight_update_totals_including_repeats"].items()}
        self.bias_update_totals = {k:int(v) for k,v in state["bias_update_totals_including_repeats"].items()}


@torch.no_grad()
def evaluate_batches(model: nn.Module, batches: Iterable[tuple[Tensor, Tensor | Mapping[str, Any]]], *, heads: Mapping[str, nn.Linear] | None = None, scan_mode: str | None = None) -> dict[str, Any]:
    """Pure evaluation. No target labels enter forward or routing."""
    model.eval()
    heads = dict(heads) if heads is not None else _head_modules(model)
    device = next(model.parameters()).device
    sums: dict[str, float] = {}
    counts: dict[str, int] = {}
    kinds: dict[str, str] = {}
    n_batches = 0
    for inputs, target_values in batches:
        targets = _canonical_targets(target_values, heads)
        kwargs = {"scan_mode": scan_mode} if scan_mode is not None else {}
        if hasattr(model, "lm_head") and not hasattr(model, "heads"):
            kwargs["return_logits"] = False
        if hasattr(model, "input_projection"):
            inputs = inputs.to(device=device, dtype=model.input_projection.weight.dtype)
        else:
            inputs = inputs.to(device)
        output = model(inputs, **kwargs)
        _, details = objective(output["hidden"], heads, targets)
        for name, detail in details.items():
            count = detail["active_components"]
            sums[name] = sums.get(name, 0.0) + count * detail["loss"]
            counts[name] = counts.get(name, 0) + count
            kinds[name] = detail["kind"]
        n_batches += 1
    metrics = {}
    for name, total in sums.items():
        count = counts[name]
        mean = total / count if count else None
        metrics[name] = {"loss": mean, "active_components": count, "kind": kinds[name]}
        if kinds[name] == "ce" and mean is not None:
            metrics[name]["perplexity"] = math.exp(mean) if mean < 700 else None
    return {"batches": n_batches, "heads": metrics, "training_updates": 0}
