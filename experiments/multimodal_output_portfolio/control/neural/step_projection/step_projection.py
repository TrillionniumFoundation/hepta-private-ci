"""Primary-loss half-space projection of two actual AdamW candidate steps.

The moments are local shadow histories evaluated along each arm's actual path.
This is not a reconstruction of either independently trained control path.
Only the selected candidate is assigned to the actual model parameters.
"""
import torch
from torch import nn


def flat(values, dtype=torch.float64):
    return torch.cat([value.detach().reshape(-1).to(dtype) for value in values])


def split(vector, parameters):
    values, start = [], 0
    for parameter in parameters:
        stop = start + parameter.numel()
        values.append(vector[start:stop].reshape_as(parameter).to(parameter.dtype))
        start = stop
    if start != vector.numel():
        raise ValueError("flat parameter length mismatch")
    return values


def project(primary, mixed, gradient):
    """Return an F32-applicable candidate with an audited F64 half-space check.

    Mathematically this is the Euclidean projection of mixed-primary onto
    {d: gradient dot d <= 0}. After casting, at most two conservative corrections
    are attempted. Remaining positive residual falls back to primary. The guard
    does not use a loss evaluation, target value, or heldout observation.
    """
    if primary.dtype != torch.float32 or mixed.dtype != torch.float32:
        raise TypeError("frozen implementation requires float32 parameter vectors")
    p, m, g = primary.double(), mixed.double(), gradient.double()
    if not all(bool(torch.isfinite(v).all()) for v in (p, m, g)):
        raise ArithmeticError("nonfinite projection input")
    delta = m - p
    g2 = torch.dot(g, g)
    before = torch.dot(g, delta)
    coefficient = torch.where(g2 > 0, before.clamp_min(0) / g2.clamp_min(torch.finfo(g.dtype).tiny),
                              torch.zeros_like(g2))
    ideal = m - coefficient * g
    ideal_residual = torch.dot(g, ideal - p)
    candidate = ideal.float()
    corrections = 0
    correction_norm = torch.zeros((), dtype=torch.float64, device=p.device)
    for _ in range(2):
        residue = torch.dot(g, candidate.double() - p)
        if not bool(residue > 0):
            break
        if not bool(g2 > 0):
            raise ArithmeticError("positive dot product with a zero gradient")
        magnitude = (g.abs() * (candidate.double().abs() + p.abs()
                                + torch.finfo(torch.float32).tiny)).sum()
        margin = 4 * torch.finfo(torch.float32).eps * magnitude
        correction = (residue + margin) / g2 * g
        correction_norm += correction.norm()
        candidate = (candidate.double() - correction).float()
        corrections += 1
    applied_residual = torch.dot(g, candidate.double() - p)
    fallback = bool(applied_residual > 0)
    if fallback:
        candidate = primary.clone()
        applied_residual = torch.dot(g, candidate.double() - p)
    if not bool(torch.isfinite(candidate).all()) or bool(applied_residual > 0):
        raise ArithmeticError("failed finite projection certificate")
    return candidate, {
        "mixed_extra_linearized_loss": float(before),
        "ideal_extra_linearized_loss": float(ideal_residual),
        "projected_extra_linearized_loss": float(applied_residual),
        "projection_coefficient": float(coefficient),
        "projected": bool(before > 0), "zero_native_gradient": bool(g2 == 0),
        "roundoff_corrections": corrections, "roundoff_fallback": fallback,
        "requested_roundoff_correction_norm_sum": float(correction_norm),
        "native_gradient_norm": float(g2.sqrt()),
        "mixed_extra_step_norm": float(delta.norm()),
        "projected_extra_step_norm": float((candidate.double() - p).norm()),
        "projection_change_norm": float((candidate.double() - m).norm()),
    }


class ShadowAdamW:
    """Two native Torch AdamW states; parameters are reset, moments persist."""
    def __init__(self, parameters, optimizer_settings, clip_norm, names):
        self.parameters = list(parameters)
        self.names = list(names)
        if len(self.names) != len(self.parameters):
            raise ValueError("parameter-name mismatch")
        if any(p.dtype != torch.float32 or not p.requires_grad for p in self.parameters):
            raise ValueError("all actual parameters must be trainable float32")
        self.shadow = {kind: [nn.Parameter(p.detach().clone()) for p in self.parameters]
                       for kind in ("primary", "mixed")}
        self.optimizers = {kind: torch.optim.AdamW(values, **optimizer_settings)
                           for kind, values in self.shadow.items()}
        self.clip_norm = clip_norm
        self.steps = 0

    @torch.no_grad()
    def candidates(self, native_gradient, auxiliary_gradient, coefficient):
        if len(native_gradient) != len(self.parameters) or len(auxiliary_gradient) != len(self.parameters):
            raise ValueError("gradient list length mismatch")
        if any(value is None for value in native_gradient):
            raise ValueError("native plus connected zero-CE graph must reach every trainable parameter")
        g = flat(native_gradient)
        h = flat([torch.zeros_like(p) if value is None else value
                  for p, value in zip(self.parameters, auxiliary_gradient)])
        if not bool(torch.isfinite(g).all()) or not bool(torch.isfinite(h).all()):
            raise ArithmeticError("nonfinite raw gradient")
        gradients = {
            "primary": native_gradient,
            "mixed": [gp + coefficient * (torch.zeros_like(p) if ha is None else ha)
                      for p, gp, ha in zip(self.parameters, native_gradient, auxiliary_gradient)]}
        norms, clips = {}, {}
        for kind, values in self.shadow.items():
            optimizer = self.optimizers[kind]
            optimizer.zero_grad(set_to_none=True)
            for shadow, actual, grad in zip(values, self.parameters, gradients[kind]):
                shadow.copy_(actual)
                # Every true full-objective gradient is non-None. Frozen model
                # parameters never enter either optimizer, hence receive no decay.
                shadow.grad = grad.detach().clone()
            norm = nn.utils.clip_grad_norm_(values, self.clip_norm,
                                           error_if_nonfinite=True, foreach=False)
            norms[kind] = float(norm)
            clips[kind] = float((self.clip_norm / (norm + 1e-6)).clamp(max=1))
            optimizer.step()
        primary = flat(self.shadow["primary"], torch.float32)
        mixed = flat(self.shadow["mixed"], torch.float32)
        projected, record = project(primary, mixed, g)
        before = flat(self.parameters)
        gn, hn = g.norm(), h.norm()
        cosine = torch.dot(g, h) / (gn * hn).clamp_min(torch.finfo(g.dtype).tiny)
        record.update(step=self.steps + 1, primary_preclip_norm=norms["primary"],
                      mixed_preclip_norm=norms["mixed"], auxiliary_gradient_norm=float(hn),
                      primary_clip_coefficient=clips["primary"],
                      mixed_clip_coefficient=clips["mixed"],
                      native_auxiliary_gradient_dot=float(torch.dot(g, h)),
                      native_auxiliary_gradient_cosine=float(cosine),
                      cosine_defined=bool(gn > 0 and hn > 0),
                      primary_linearized_loss=float(torch.dot(g, primary.double() - before)),
                      mixed_linearized_loss=float(torch.dot(g, mixed.double() - before)),
                      projected_linearized_loss=float(torch.dot(g, projected.double() - before)),
                      primary_step_norm=float((primary.double() - before).norm()),
                      mixed_step_norm=float((mixed.double() - before).norm()),
                      projected_step_norm=float((projected.double() - before).norm()))
        offsets = {}
        start = 0
        for name, parameter in zip(self.names, self.parameters):
            group = ("auxiliary" if name.startswith("auxiliary.") else
                     "heads" if name.startswith("generator.heads.") else
                     "core" if name.startswith("generator.core.") else "encoder_fuse")
            offsets.setdefault(group, []).append((start, start + parameter.numel()))
            start += parameter.numel()
        record["groups"] = {}
        for group, intervals in offsets.items():
            gg = torch.cat([g[lo:hi] for lo, hi in intervals])
            hh = torch.cat([h[lo:hi] for lo, hi in intervals])
            delta = torch.cat([(mixed.double() - primary.double())[lo:hi] for lo, hi in intervals])
            record["groups"][group] = {
                "native_gradient_norm": float(gg.norm()),
                "auxiliary_gradient_norm": float(hh.norm()),
                "gradient_dot": float(torch.dot(gg, hh)),
                "mixed_extra_linearized_loss": float(torch.dot(gg, delta))}
        self.steps += 1
        return {"primary": primary, "mixed": mixed, "projected": projected}, record

    @torch.no_grad()
    def apply(self, candidate):
        for parameter, value in zip(self.parameters, split(candidate, self.parameters)):
            parameter.copy_(value)
        if not torch.equal(flat(self.parameters, torch.float32), candidate):
            raise ArithmeticError("actual assigned parameters differ from selected candidate")

    def state_dict(self):
        return {"steps": self.steps, "names": self.names,
                "primary": self.optimizers["primary"].state_dict(),
                "mixed": self.optimizers["mixed"].state_dict(),
                "semantics": "moments at current arm path; candidate parameter arrays reset to actual parameters before each step"}
