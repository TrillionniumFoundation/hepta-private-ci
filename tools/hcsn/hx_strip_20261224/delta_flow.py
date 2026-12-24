"""FP32 increments around the FP64 zero-drive trajectory. Eight frames, optional per-unit contracts."""

import torch
from torch import nn
from hepta_flow import BoundaryFlow, split_channels
from contracts import coefficients


def pair32(a):
    hi = a.float()
    lo = (a - hi.double()).float()
    return torch.stack([hi, lo], -1)


def dtanh(t, delta):
    # t is tanh of the reference input.
    v = delta.tanh()
    return (1 - t.square()) * v / (1 + t * v)


def centered_axis(origin, r):
    move = (r + 0.5).floor()
    index = (origin + move).long()
    index = index[..., None] + torch.arange(-1, 2, device=r.device)
    d = r - move
    return index, torch.stack(
        [0.5 * (0.5 - d).square(), 0.75 - d.square(), 0.5 * (0.5 + d).square()], -1
    )


def interpolate(rows, w):
    low, mid, high = rows.unbind(-2)
    return mid + w[..., 0, None] * (low - mid) + w[..., 2, None] * (high - mid)


class CenteredFlow(nn.Module):
    """Return only M(b - b_zero), a centered message relative to the baseline trajectory."""

    @torch.no_grad()
    def __init__(self):
        super().__init__()
        ref = BoundaryFlow(dtype=torch.double)
        nominal = coefficients(torch.zeros(1, 2, dtype=torch.double))[0]

        def merged(values):
            s, a, p = split_channels(values, nominal)
            return torch.stack([s, 8 * a + 6 * (p - s)], -1)

        def add(name, x):
            self.register_buffer(name, x.float().contiguous(), persistent=False)

        add("grid", pair32(merged(ref.grid)))
        add("mix", ref.mix)
        add("center", ref.center)
        add("nominal", nominal)
        add("directions", ref.grid[..., 3:])
        add("rest", ref.rest[3:])
        _, c, p = split_channels(ref.rest, nominal)
        response = ref(torch.zeros(1, 8, 1, dtype=torch.double))
        zero = torch.zeros(1, dtype=torch.double)
        clocks, bounds, emissions = [
            torch.cat([zero, torch.cat(a).flatten()]) for a in response.state
        ]
        add("time_base", (4 * bounds[:-1]).tanh())
        add("mass_base", emissions[1:])
        add(
            "feedback_base",
            (8 * (response.call.flatten() - c) + 6 * (response.put.flatten() - p)).tanh(),
        )
        add("message_zero", response.message)
        for i in range(8):
            starts = [0, *range(3, i + 1)]
            ages = clocks[i + 1] - clocks[starts]
            dist = 0.2 - bounds[starts]
            grid = torch.stack([ages * 256, (dist - 0.05) * 640], -1)
            mid = (grid + 0.5).floor()
            add(f"origin{i}", mid)
            add(f"offset{i}", grid - mid)
            base = merged(ref.sample(ages, dist))
            add(f"base{i}", pair32(base))
            # Subtract the constant arithmetic residual produced by the same FP32 evaluation.
            z = torch.zeros(len(starts), 1, 1)
            add(f"drift{i}", self.sample(i, z, z))

    def sample(self, i, age_delta, dist_delta, delta_c=None):
        anchor = getattr(self, f"origin{i}")[:, None, None, :]
        offset = getattr(self, f"offset{i}")[:, None, None, :]
        a, wa = centered_axis(anchor[..., 0], offset[..., 0] + age_delta * 256)
        b, wb = centered_axis(anchor[..., 1], offset[..., 1] + dist_delta * 640)
        pairs = self.grid[a.unsqueeze(-1), b.unsqueeze(-2)]
        ref = getattr(self, f"base{i}")[:, None, None, None, None, :, :]
        delta = pairs - ref
        field = delta[..., 0] + delta[..., 1]
        result = interpolate(interpolate(field, wb.unsqueeze(-2)), wa)
        if delta_c is not None:
            terms = self.directions[a.unsqueeze(-1), b.unsqueeze(-2)]
            vec = interpolate(interpolate(terms, wb.unsqueeze(-2)), wa)
            survival, h = result.unbind(-1)
            result = torch.stack([survival, h + (vec * delta_c).sum(-1)], -1)
        return result

    def forward(self, drive, logits=None):
        if drive.ndim != 3 or not drive.numel() or not 1 <= drive.size(1) <= 8:
            raise ValueError("expected nonempty [batch, 1 to 8 frames, units]")
        if (
            drive.device != self.grid.device
            or drive.dtype != torch.float32
            or self.grid.dtype != torch.float32
        ):
            raise ValueError("FP32 reference increments require FP32 inputs and buffers")
        delta_c = None
        if logits is not None:
            if (
                logits.shape != (drive.size(-1), 2)
                or logits.device != drive.device
                or logits.dtype != drive.dtype
            ):
                raise ValueError("expected matching [units,2] logits")
            delta_c = coefficients(logits) - self.nominal
        zero = torch.zeros_like(drive[:, 0])
        clocks = [zero]
        bounds = [zero]
        fires = []
        for i, d in enumerate(drive.unbind(1)):
            time = clocks[-1] + 0.07 * dtanh(self.time_base[i], d + 4 * bounds[-1])
            history = range(3, i + 1)
            ages = time - torch.stack([zero, *(clocks[j] for j in history)])
            dist = -torch.stack([zero, *(bounds[j] for j in history)])
            changes = self.sample(i, ages, dist, delta_c) - getattr(self, f"drift{i}")
            base = getattr(self, f"base{i}")[:, None, None, :, 0]
            weights = torch.cat([d.new_ones(1), self.mass_base[: max(i - 2, 0)]])[
                :, None, None, None
            ]
            delta_w = torch.stack([zero, *(fires[j - 3] for j in history)])[..., None]
            survived, feedback = (weights * changes + delta_w * (base + changes)).sum(0).unbind(-1)
            if delta_c is not None:
                feedback = feedback - (self.rest * delta_c).sum(-1)
            fires.append(-sum(fires[-2:], zero) - survived)
            bounds.append(0.35 * bounds[-1] + 0.08775 * dtanh(self.feedback_base[i], feedback))
            clocks.append(time)
        # Keep identical accumulation order for prefixes.
        return torch.stack(
            [
                sum((self.mix[i, j] * bounds[j + 1] for j in range(i + 1)), zero)
                for i in range(len(bounds) - 1)
            ],
            1,
        )


class CenteredNetwork(nn.Module):
    """Share an existing model's parameters. Only the eight-frame computation changes."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.delta = CenteredFlow().to(model.head.weight.device)
        if (
            model.head.weight.dtype != torch.float32
            or not torch.equal(model.flow.mix, self.delta.mix)
            or not torch.equal(model.flow.center, self.delta.center)
        ):
            raise ValueError(
                "expected a calibrated FP32 network with the original causal transform"
            )

    def encode(self, x):
        if x.ndim != 3 or not x.numel() or x.shape[1:] != (8, self.model.blocks[0].in_features):
            raise ValueError("expected one complete eight-frame window")
        for i, block in enumerate(self.model.blocks):
            driven = torch.stack([block(a.contiguous()) for a in x.unbind(1)], 1)
            x = self.delta(driven, self.model.contract_logit[i]) + self.delta.message_zero
        return x

    def forward(self, x):
        return self.model.head(self.encode(x).flatten(1))
