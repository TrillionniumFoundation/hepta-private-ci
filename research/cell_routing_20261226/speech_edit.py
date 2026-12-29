"""A local projection write and analytic inversion of the real HCSN ready dynamics."""
from math import sqrt
from time import perf_counter_ns as ns

import torch

from speech_readout import Dictionary, frames, learn, weights
from speech_replay import require

EPS = 1e-6
WIDTH = 32
LIMIT = sqrt(4*WIDTH/(5+WIDTH*EPS))


def merged(train, ids):
    x, lengths, _ = train
    start = ns()
    rows, _, meta = weights(train, ids)
    rows64 = frames(x)
    moments = []
    for shard in range(8):
        w = rows[shard::8]
        y = rows64[shard::8][w > 0]
        w = w[w > 0].reshape(-1, 1)
        moments.append((int(w.sum()), (w*y).sum(0), y.T@(w*y)))
    count = sum(r[0] for r in moments)
    require(count == meta["full_frames"] and min(r[0] for r in moments) > 0, "mass")
    mean = sum(r[1] for r in moments)/count
    cov = sum(r[2] for r in moments)/count-mean[:, None]*mean
    var, vectors = torch.linalg.eigh((cov+cov.T)/2)
    require(var[-2] > var[-3] and var[-2] > 0, "eigenspace")
    d = Dictionary(mean, vectors[:, -2:].flip(1))
    end = ns()
    ref, _ = learn(x, rows)
    gap = (ref.axes@ref.axes.T-d.axes@d.axes.T).abs().max()
    return d, dict(shard_counts=[r[0] for r in moments], mean_diff=float((ref.center-mean).abs().max()),
                   projection_diff=float(gap), second_gap=float(var[-2]-var[-3]), fit_ns=end-start,
                   entries_per_shard=1+64+64*65//2)


@torch.no_grad()
def edit(model, d):
    stem = model.stem
    p, b = stem.input_projection, stem.blocks[0]
    cfg = b.config
    require(p.weight.shape == (32, 64) and cfg.bias and cfg.rms_eps == EPS and cfg.width == WIDTH
            and cfg.initial_ready == .5 and cfg.dt_min == .05 and cfg.dt_max == 1., "architecture")
    before = {k: x.clone() for k, x in stem.state_dict().items()}
    t = ns()
    p.weight.zero_()
    p.bias.zero_()
    p.weight[:2].copy_(d.axes.T/8)
    p.bias[:2].copy_(-(d.center@d.axes)/8)
    p.bias[2] = 1.
    b.time.weight[:2].zero_()
    b.time.bias[:2].zero_()
    b.drive.weight[:2].zero_()
    b.drive.weight[0, 0] = b.drive.weight[1, 1] = .125
    b.drive.bias[:2].fill_(.825)
    elapsed = ns()-t
    written = 0
    for name, value in stem.state_dict().items():
        diff = value != before[name]
        if name.startswith("input_projection."):
            pass
        elif name.startswith(("blocks.0.time.", "blocks.0.drive.")):
            require(not diff[2:].any(), "write extent")
        else:
            require(not diff.any(), "frozen")
        written += int(diff.sum())
    require(0 < written <= 32*65+4*33, "write count")
    return dict(changed=written, elapsed_ns=elapsed)


def ready(model, x):
    start = ns()
    states = []
    for batch in x.split(16):
        out = model.stem(batch.reshape(-1, 64, 64), return_edit_cache=True)
        states.append(out["cache"]["blocks"][0]["ready"][..., :2].clone())
    r = torch.cat(states)
    require(r.dtype == torch.float32 and r.shape == (len(x), 64, 2)
            and ((r >= 0) & (r <= 1)).all(), "ready")
    return r, ns()-start


def value(h, prev):
    u = -h/8
    hit = torch.where(u >= 0, (.625+.5*u)*torch.exp(-2*u), 1-.375*torch.exp(2*u))
    rate = .5+hit
    w = -.525*rate
    return prev*torch.exp(w)-.5*torch.expm1(w)/rate


def invert(r, previous_donor=False):
    t = ns()
    now = r.double()
    past = torch.cat((torch.full_like(now[:, :1], .5), now[:, :-1]), dim=1)
    if previous_donor:
        past = past.roll(1, dims=0)
    lo, hi = torch.full_like(now, -LIMIT), torch.full_like(now, LIMIT)
    outside = (value(lo, past) < now) | (now < value(hi, past))
    for _ in range(36):
        mid = .5*(lo+hi)
        right = value(mid, past) > now
        lo, hi = torch.where(right, mid, lo), torch.where(right, hi, mid)
    h = .5*(lo+hi)
    norm = torch.linalg.vector_norm(h, dim=-1, keepdim=True)
    h = h*(LIMIT/norm.clamp_min(LIMIT))
    scale = torch.sqrt((1+WIDTH*EPS)/(WIDTH-h.square().sum(-1, keepdim=True)))
    code = (8*h*scale).float()
    elapsed = ns()-t
    require(bool(torch.isfinite(code).all()), "finite code")
    info = dict(outside=int(outside.sum()), radial=int((norm > LIMIT).sum()),
                max_residual=float((value(h, past)-now).abs().max()), solve_ns=elapsed)
    return code, info


def geometry(raw, lengths, d, code):
    # This diagnostic has access to PCM only after the code has been fixed.
    x = frames(raw)
    ideal = d.encode(raw)
    center = x-d.center
    residual = center-ideal@d.axes.T
    lhs = (center-code.double()@d.axes.T).square().sum(-1)
    floor = residual.square().sum(-1)
    excess = (ideal-code.double()).square().sum(-1)
    full = torch.arange(1, 65)*64 <= lengths[:, None]
    valid = torch.arange(4096) < lengths[:, None]
    partial = valid.view(len(x), 64, 64) & ~full[..., None]
    ideal32 = ideal.float()
    point = d.center+code.double()@d.axes.T
    direct = d.center+ideal@d.axes.T
    partial_sse = lambda z: float(((x-z).square()*partial).sum())
    return dict(complete=int(full.sum()), tail=int(partial.sum()),
                pythagoras=float((lhs-floor-excess).abs()[full].max()),
                full_sse=float(lhs[full].sum()), floor_sse=float(floor[full].sum()),
                excess_sse=float(excess[full].sum()), tail_sse=partial_sse(point),
                direct_tail_sse=partial_sse(direct), clipped=int((point.abs() > 1).sum()),
                direct_clipped=int((direct.abs() > 1).sum()),
                direct_rounded_sse=float((ideal-ideal32.double()).square().sum()),
                coordinate_max=float((code.double()-ideal).abs().max()))
