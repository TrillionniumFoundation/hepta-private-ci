"""Resumable inference cursor for pinned MUNI FlowSampler.
NFE counts batch denoiser calls, not FLOPs, time, or semantic quality.
"""
from __future__ import annotations
import hashlib
import json
import math
import torch

class BudgetExhausted(RuntimeError):
    pass

class CursorInvalid(RuntimeError):
    pass

def clone(x):
    return None if x is None else x.detach().clone()

def tensor_digest(x):
    if x is None:
        return None
    x = x.detach().contiguous().cpu()
    return hashlib.sha256(json.dumps([str(x.dtype), list(x.shape)]).encode() +
                          x.view(torch.uint8).numpy().tobytes()).hexdigest()

def stamp(model):
    return tuple((k, id(v), v._version, tuple(v.shape), str(v.dtype), str(v.device), v.data_ptr())
                 for k, v in list(model.named_parameters()) + list(model.named_buffers()))

def config(s):
    return dict(steps=int(s.steps), method=s.method, schedule=s.schedule,
                cfg_scale=float(s.cfg_scale), phi=float(s.cfg_rescale_phi),
                sampler_eps=float(s.denom_eps), noise_scale=float(s.scheduler.noise_scale),
                scheduler_eps=float(s.scheduler.denom_eps), pred_type=s.scheduler.pred_type)

class FlowCursor:
    """Inference only. Caller supplies a frozen model and its provenance ID.
    Restore requires identical model/context/plan/device/dtype. The caller
    authenticates model_id; tensor version checks are not cryptographic proof.
    """
    SCHEMA = "hepta-muni-flow-cursor-v1"

    def __init__(self, sampler, denoiser, initial_latent, grid_pos, y, y_null,
                 context, *, model_id, context_id, u_start=0., u_end=1., terminal_euler=True):
        if not isinstance(denoiser, torch.nn.Module) or denoiser.training:
            raise ValueError("A frozen eval-mode torch module is required")
        if not model_id or not context_id:
            raise ValueError("Explicit model/context provenance is required")
        if initial_latent.ndim != 3 or min(initial_latent.shape) < 1 or not torch.isfinite(initial_latent).all():
            raise ValueError("A finite nonempty (batch,tokens,channels) latent is required")
        self.sampler, self.model = sampler, denoiser
        self.plan = config(sampler)
        if self.plan["steps"] < 1 or self.plan["method"] not in ("euler", "heun"):
            raise ValueError("Unsupported integration plan")
        for k in ("cfg_scale", "phi", "sampler_eps", "noise_scale", "scheduler_eps"):
            if not math.isfinite(self.plan[k]):
                raise ValueError("Nonfinite sampler setting")
        if not 0 <= self.plan["phi"] <= 1 or min(self.plan[k] for k in ("sampler_eps", "noise_scale", "scheduler_eps")) <= 0:
            raise ValueError("Invalid rescaling or denominator floor")
        if not 0 <= u_start < u_end <= 1:
            raise ValueError("Integration interval must lie in [0,1]")
        self.interval, self.terminal_euler = [float(u_start), float(u_end)], bool(terminal_euler)
        self.grid = clone(sampler.make_timestep_grid(u_start, u_end, initial_latent.device))
        if self.grid.shape != (self.plan["steps"] + 1,) or not torch.isfinite(self.grid).all() or not torch.all(self.grid[1:] > self.grid[:-1]):
            raise ValueError("Grid must be finite and strictly increasing")
        self.x0, self.x = clone(initial_latent), clone(initial_latent)
        self.pos, self.y, self.null, self.context = map(clone, (grid_pos, y, y_null, context))
        batch = initial_latent.shape[0]
        if y.shape != (batch,) or y_null.shape != (batch,) or (context is not None and context.shape[0] != batch):
            raise ValueError("Conditioning batch geometry")
        if any(v is not None and v.device != initial_latent.device for v in (grid_pos, y, y_null, context)):
            raise ValueError("All tensors must share a device")
        self.identity = dict(model_id=model_id, context_id=context_id,
            context_sha256=tensor_digest(context), grid_position_sha256=tensor_digest(grid_pos),
            label_sha256=tensor_digest(y), null_label_sha256=tensor_digest(y_null),
            initial_latent_sha256=tensor_digest(initial_latent),
            dtype=str(initial_latent.dtype), device=str(initial_latent.device))
        self.model_stamp = stamp(denoiser)
        self.index = self.nfe = 0
        self.failed = self.stopped = False
        self.ledger = []

    @property
    def done(self):
        return self.stopped or self.failed or self.index == self.plan["steps"]

    def value(self):
        return clone(self.x)

    def method(self, i):
        return "euler" if self.terminal_euler and i == self.plan["steps"] - 1 else self.plan["method"]

    def next_nfe(self):
        if self.done:
            return 0
        return (1 if self.method(self.index) == "euler" else 2) * (1 if self.plan["cfg_scale"] == 1. else 2)

    def check_frozen(self):
        if self.model.training or stamp(self.model) != self.model_stamp:
            raise CursorInvalid("Backbone mode or registered tensors changed")
        if config(self.sampler) != self.plan:
            raise CursorInvalid("Sampler configuration changed")

    @torch.inference_mode()
    def advance(self, total_nfe_budget):
        if isinstance(total_nfe_budget, bool) or not isinstance(total_nfe_budget, int) or total_nfe_budget < 0:
            raise ValueError("Budget must be a nonnegative integer")
        if self.done:
            raise CursorInvalid("Cursor is terminal")
        self.check_frozen()
        reserve = self.next_nfe()
        if self.nfe + reserve > total_nfe_budget:
            raise BudgetExhausted("Insufficient NFE for an entire step")
        calls = 0
        def counted(*args, **kwargs):
            nonlocal calls
            if calls >= reserve:
                raise CursorInvalid("Sampler exceeded its reserved calls")
            calls += 1
            return self.model(*args, **kwargs)
        row = dict(index=self.index, method=self.method(self.index),
                   u=float(self.grid[self.index]), u_next=float(self.grid[self.index + 1]),
                   reserved_nfe=reserve)
        try:
            value = self.sampler.step(self.x, self.pos, self.grid[self.index], self.grid[self.index + 1],
                                     counted, self.y, self.null, z_cond=self.context, method=row["method"])
            self.check_frozen()
            if calls != reserve or value.shape != self.x.shape or value.dtype != self.x.dtype or value.device != self.x.device or not torch.isfinite(value).all():
                raise CursorInvalid("Invalid successor or unexpected call count")
        except Exception as exc:
            self.nfe += calls
            self.failed = True
            row.update(actual_nfe=calls, status="failed", error=type(exc).__name__)
            self.ledger.append(row)
            raise
        self.nfe += calls
        self.x = clone(value)
        self.index += 1
        row.update(actual_nfe=calls, status="completed")
        self.ledger.append(row)
        return self.value()

    def stop(self):
        if self.failed:
            raise CursorInvalid("A failed cursor cannot become a successful STOP")
        self.stopped = True
        return self.value()

    def snapshot(self):
        self.check_frozen()
        return dict(schema=self.SCHEMA, plan=dict(self.plan), identity=dict(self.identity),
                    interval=list(self.interval), terminal_euler=self.terminal_euler,
                    initial_latent=clone(self.x0), latent=self.value(), grid=clone(self.grid),
                    index=self.index, nfe=self.nfe, sample_nfe=self.nfe * self.x.shape[0],
                    stopped=self.stopped, failed=self.failed, ledger=[dict(r) for r in self.ledger])

    @classmethod
    def restore(cls, state, sampler, denoiser, grid_pos, y, y_null, context, *, model_id, context_id):
        if state["schema"] != cls.SCHEMA or state["failed"]:
            raise CursorInvalid("Unsupported or failed snapshot")
        v = cls(sampler, denoiser, state["initial_latent"], grid_pos, y, y_null, context,
                model_id=model_id, context_id=context_id, u_start=state["interval"][0],
                u_end=state["interval"][1], terminal_euler=state["terminal_euler"])
        if state["identity"] != v.identity or state["plan"] != v.plan or not torch.equal(state["grid"], v.grid):
            raise CursorInvalid("Snapshot provenance or schedule mismatch")
        i = state["index"]
        if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i <= v.plan["steps"] or len(state["ledger"]) != i:
            raise CursorInvalid("Invalid snapshot position or ledger length")
        spent = 0
        branches = 1 if v.plan["cfg_scale"] == 1. else 2
        for j, r in enumerate(state["ledger"]):
            method = v.method(j)
            cost = branches * (1 if method == "euler" else 2)
            expected = dict(index=j, method=method, u=float(v.grid[j]), u_next=float(v.grid[j + 1]),
                            reserved_nfe=cost, actual_nfe=cost, status="completed")
            if r != expected:
                raise CursorInvalid("Snapshot ledger mismatch")
            spent += cost
        x = state["latent"]
        if spent != state["nfe"] or state["sample_nfe"] != spent * v.x.shape[0] or x.shape != v.x.shape or x.dtype != v.x.dtype or x.device != v.x.device or not torch.isfinite(x).all():
            raise CursorInvalid("Invalid snapshot latent or accumulated cost")
        v.x, v.index, v.nfe = clone(x), i, spent
        v.ledger, v.stopped = [dict(r) for r in state["ledger"]], bool(state["stopped"])
        return v
