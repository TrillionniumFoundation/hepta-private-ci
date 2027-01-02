"""SOURCE_ONLY causal local ridge motion prior for the saved 4xRGB32 task.

This module has not been imported, parsed as Python, qualified, or run.
It proposes new behavior; it is not the already-tested local_motion_hcsn.py.
All inference inputs are four observed frames. There is no target argument.
"""
from dataclasses import dataclass

import torch
from torch import Tensor
import torch.nn.functional as F

SIDE = 32
CONTEXT = 4
HORIZONS = 4
MAX_BATCH = 8
RIDGE = 2.0 ** -10
MAX_FLOW_PIXELS = 1.0
PROFILE = "hepta.causal-local-ridge-motion.source-only.v1"


def need(condition, message):
    if not bool(condition):
        raise ValueError(message)


@dataclass(frozen=True)
class MotionPrior:
    flow: Tensor
    texture_ratio: Tensor
    past_linear_fit_rms: Tensor
    valid_rows: Tensor


def context_domain(context):
    need(isinstance(context, Tensor), "context must be a Tensor")
    need(context.device.type == "cpu", "CPU input required")
    need(context.dtype == torch.float32, "float32 input required")
    need(context.ndim == 5, "context must have five dimensions")
    need(1 <= context.shape[0] <= MAX_BATCH, "batch outside fixed domain")
    need(tuple(context.shape[1:]) == (CONTEXT, 3, SIDE, SIDE),
         "expected B x 4 x 3 x 32 x 32")
    need(torch.isfinite(context).all(), "nonfinite context")
    need((context >= 0).all() and (context <= 1).all(),
         "context outside [0,1]")


def _box_ridge(xx, xy, yy, hx, hy):
    """Five candidates solve the real-arithmetic, strictly convex 2D box QP.

    Float64 evaluation below is a proposal, not an outward-rounded certificate.
    Component clipping of the unconstrained solution is NOT the box-QP solver.
    """
    a = xx + RIDGE
    d = yy + RIDGE
    det = a * d - xy * xy
    need(torch.isfinite(det).all() and (det > 0).all(),
         "nonpositive or nonfinite computed ridge determinant")
    ux = (d * hx - xy * hy) / det
    uy = (a * hy - xy * hx) / det
    need(torch.isfinite(ux).all() and torch.isfinite(uy).all(),
         "nonfinite unconstrained solution")
    unconstrained = torch.stack((ux, uy), dim=1)
    inside = (unconstrained.abs() <= MAX_FLOW_PIXELS).all(
        dim=1, keepdim=True)
    interior_or_zero = torch.where(
        inside, unconstrained, torch.zeros_like(unconstrained))
    lo = torch.full_like(xx, -MAX_FLOW_PIXELS)
    hi = torch.full_like(xx, MAX_FLOW_PIXELS)

    def clipped(value):
        return value.clamp(-MAX_FLOW_PIXELS, MAX_FLOW_PIXELS)

    x_minus = torch.stack((lo, clipped((hy - xy * lo) / d)), dim=1)
    x_plus = torch.stack((hi, clipped((hy - xy * hi) / d)), dim=1)
    y_minus = torch.stack((clipped((hx - xy * lo) / a), lo), dim=1)
    y_plus = torch.stack((clipped((hx - xy * hi) / a), hi), dim=1)
    candidates = torch.stack(
        (interior_or_zero, x_minus, x_plus, y_minus, y_plus), dim=1)
    vx, vy = candidates[:, :, 0], candidates[:, :, 1]
    energy = 0.5 * (
        a[:, None] * vx.square()
        + 2.0 * xy[:, None] * vx * vy
        + d[:, None] * vy.square()
    ) - hx[:, None] * vx - hy[:, None] * vy
    need(torch.isfinite(energy).all(), "nonfinite candidate energy")
    # First index wins numerical ties; no random candidate search.
    choice = energy.argmin(dim=1, keepdim=True)
    index = choice.unsqueeze(2).expand(-1, 1, 2, SIDE, SIDE)
    best = candidates.gather(1, index).squeeze(1)
    need(torch.isfinite(best).all(), "nonfinite selected displacement")
    need((best.abs() <= MAX_FLOW_PIXELS).all(), "QP box violation")
    return best


@torch.no_grad()
def estimate_motion(context):
    """Use exactly three observed adjacent pairs, RGB, and 3x3 neighborhoods."""
    context_domain(context)
    batch = context.shape[0]
    observed = context.detach().to(dtype=torch.float64)
    previous = observed[:, :-1]
    following = observed[:, 1:]
    gx = torch.zeros_like(previous)
    gy = torch.zeros_like(previous)
    # Derivative equations exist only where both central differences are valid.
    gx[..., 1:-1, 1:-1] = 0.5 * (
        previous[..., 1:-1, 2:] - previous[..., 1:-1, :-2])
    gy[..., 1:-1, 1:-1] = 0.5 * (
        previous[..., 2:, 1:-1] - previous[..., :-2, 1:-1])
    valid = torch.zeros((1, 1, SIDE, SIDE), dtype=torch.float64)
    valid[..., 1:-1, 1:-1] = 1.0
    b = (previous - following) * valid[:, None]
    # Normal equation: sum w g g^T d = sum w g (previous - following).
    # Positive x displacement therefore samples the previous image to the left.
    stats = torch.stack(
        (gx.square(), gx * gy, gy.square(), gx * b, gy * b, b.square()),
        dim=1,
    ).sum(dim=(2, 3))
    local_sums = F.unfold(stats, kernel_size=3, padding=1).reshape(
        batch, 6, 9, SIDE, SIDE).sum(dim=2)
    valid_sites = F.unfold(valid, kernel_size=3, padding=1).sum(dim=1)
    valid_sites = valid_sites.reshape(1, 1, SIDE, SIDE)
    rows = valid_sites * ((CONTEXT - 1) * 3)
    need((rows >= 9).all() and (rows <= 81).all(),
         "invalid derivative-row count")
    means = local_sums / rows
    need(torch.isfinite(means).all(), "nonfinite normal-equation statistics")
    xx, xy, yy, hx, hy, bb = means.unbind(dim=1)
    displacement = _box_ridge(xx, xy, yy, hx, hy)
    dx, dy = displacement[:, 0], displacement[:, 1]
    fit_squared = (
        bb - 2.0 * (hx * dx + hy * dy)
        + xx * dx.square() + 2.0 * xy * dx * dy + yy * dy.square()
    )
    eig_min = 0.5 * (
        xx + yy - torch.sqrt((xx - yy).square() + 4.0 * xy.square()))
    need(torch.isfinite(fit_squared).all() and torch.isfinite(eig_min).all(),
         "nonfinite preprojection diagnostics")
    # These are descriptive past-data diagnostics, not future probabilities.
    # Nonnegative projections below only remove negative numerical roundoff.
    eig_min = eig_min.clamp_min(0.0)
    texture = eig_min / (eig_min + RIDGE)
    fit_rms = fit_squared.clamp_min(0.0).sqrt()
    need(torch.isfinite(texture).all() and torch.isfinite(fit_rms).all(),
         "nonfinite past-data diagnostics")
    flow = displacement.permute(0, 2, 3, 1).contiguous().to(torch.float32)
    need(torch.isfinite(flow).all(), "nonfinite float32 displacement")
    need((flow.abs() <= MAX_FLOW_PIXELS).all(), "float32 box violation")
    return MotionPrior(
        flow=flow,
        texture_ratio=texture[:, None],
        past_linear_fit_rms=fit_rms[:, None],
        valid_rows=rows.to(torch.int64),
    )


@torch.no_grad()
def fixed_backward_warp(frame, flow):
    """No-grad baseline only: positive flow samples at p - flow(p).

    Learned HCSN decode must retain its original differentiable grid_sample.
    """
    need(isinstance(frame, Tensor) and isinstance(flow, Tensor),
         "frame and flow must be Tensors")
    need(frame.device.type == "cpu" and flow.device.type == "cpu",
         "CPU warp inputs required")
    need(frame.dtype == torch.float32 and flow.dtype == torch.float32,
         "float32 warp inputs required")
    need(frame.ndim == 4 and 1 <= frame.shape[0] <= MAX_BATCH,
         "invalid frame shape or batch")
    need(tuple(frame.shape[1:]) == (3, SIDE, SIDE), "invalid RGB frame")
    need(tuple(flow.shape) == (frame.shape[0], SIDE, SIDE, 2),
         "invalid displacement shape")
    need(torch.isfinite(frame).all() and torch.isfinite(flow).all(),
         "nonfinite warp input")
    need((frame >= 0).all() and (frame <= 1).all(),
         "frame outside [0,1]")
    need((flow.abs() <= MAX_FLOW_PIXELS).all(), "flow outside fixed box")
    axis = (torch.arange(SIDE, dtype=torch.float32) + 0.5) * (2.0 / SIDE) - 1.0
    grid_y, grid_x = torch.meshgrid(axis, axis, indexing="ij")
    base = torch.stack((grid_x, grid_y), dim=-1)[None]
    grid = base - flow * (2.0 / SIDE)
    need(torch.isfinite(grid).all(), "nonfinite sampler grid")
    out = F.grid_sample(
        frame, grid, mode="bilinear", padding_mode="border",
        align_corners=False)
    need(torch.isfinite(out).all(), "nonfinite sampled output")
    return out.clamp(0.0, 1.0)


@torch.no_grad()
def fixed_motion_candidate(context):
    """One prior estimate, four recursive warps; no HCSN or learned parameter."""
    prior = estimate_motion(context)
    frame = context[:, -1].detach().clone()
    outputs = []
    for _ in range(HORIZONS):
        frame = fixed_backward_warp(frame, prior.flow)
        outputs.append(frame)
    return torch.stack(outputs, dim=1), prior
