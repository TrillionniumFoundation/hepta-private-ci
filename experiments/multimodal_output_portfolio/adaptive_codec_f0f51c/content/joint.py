"""Joint multimodal prediction and causal selection of one revised output.

All four scores use the same fixed units as the speech task. Query a second
window at most once. At that time either keep the base package or spend a
single refinement slot on just one of text, still, waveform, or movie.
"""

import torch
from torch import nn
from torch.nn import functional as F

from qvi_torch import DT, LOW, QVI, SPAN, validate

T = torch.float64
MODES = ("script", "image", "audio", "video")
# Delivery now, or buy A/V then pick keep/text/image/audio/video.
FEES = (0.0,) + tuple(b / 64 + int(k > 0) / 128 for b in (1, 2) for k in range(5))
RELAX = 1 - (1 - 1.5 * DT) ** 4


class Joint(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        if kind not in ("direct", "qvi", "open", "supervised"):
            raise ValueError("arm")
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encoder = nn.Sequential(
                nn.Linear(260, 96, dtype=T),
                nn.SiLU(),
                nn.Linear(96, 64, dtype=T),
                nn.LayerNorm(64, dtype=T),
            )
            self.drive = nn.Linear(64, 5, dtype=T)
            self.root = nn.Linear(8, 3, dtype=T)
            self.child = nn.Linear(18, 5, dtype=T)
            self.predict = nn.Sequential(nn.Linear(72, 64, dtype=T), nn.SiLU())
            self.text = nn.Linear(64, 1, dtype=T)
            self.acoustic = nn.Linear(64, 64, dtype=T)
            self.visual = nn.Linear(64, 320, dtype=T)
            # Preserve strong persistence at initialization, without zeroing
            # the derivative to the common representation.
            with torch.no_grad():
                self.visual.weight.mul_(0.02)
                self.visual.bias.zero_()
            if kind == "direct":
                self.start = nn.Linear(5, 8, dtype=T)
                self.update = nn.Linear(13, 8, dtype=T)
            else:
                self.physical = QVI(
                    torch.randn(76, dtype=T) * 0.25, torch.randn(8, 6, dtype=T) * 0.4
                )

    def encode(self, x, mask):
        if (
            x.ndim != 2
            or x.shape[1] != 257
            or x.dtype != T
            or not torch.isfinite(x).all()
        ):
            raise ValueError("bad features")
        h = self.encoder(torch.cat((x, F.one_hot(mask, 3).to(x)), 1))
        return h, self.drive(h).tanh()

    def decode(self, memory, state):
        hidden = self.predict(torch.cat((memory, state), 1))
        return (
            self.text(hidden)[:, 0],
            F.softplus(self.acoustic(hidden)).view(-1, 4, 16),
            0.12 * self.visual(hidden).tanh().view(-1, 5, 8, 8),
        )

    def begin(self, x):
        h, u = self.encode(x, torch.zeros(len(x), dtype=torch.long, device=x.device))
        if self.kind == "direct":
            st = self.start(u).tanh()
            f = st
        else:
            st = self.physical.advance(self.physical.begin(u), u, 4)
            validate(st)
            f = 2 * (st[0] - LOW) / SPAN - 1
        return self.root(f), (st, f), self.decode(h, f)

    def resume(self, carry, grant, x):
        st, f = carry
        if (
            grant.shape != (len(x),)
            or len(f) != len(x)
            or grant.dtype != torch.long
            or grant.min() < 1
            or grant.max() > 2
        ):
            raise ValueError("invalid observation")
        h, u = self.encode(x, grant)
        if self.kind == "direct":
            new = self.update(torch.cat((st, u), 1)).tanh()
            change = new - f
        else:
            next_state = self.physical.advance(st, u, 4)
            validate(next_state)
            new = 2 * (next_state[0] - LOW) / SPAN - 1
            change = (new - f) / RELAX
        # Open control may exploit the purchased window in content prediction
        # but is forbidden to condition the output allocation on it.
        visible = torch.zeros_like(change) if self.kind == "open" else change
        choice = self.child(torch.cat((f, visible, F.one_hot(grant - 1, 2).to(f)), 1))
        return choice, self.decode(h, new)

    def forward(self, x):
        if x.ndim != 3 or x.shape[1:] != (3, 257):
            raise ValueError("expected three information sets")
        r, (st, f), first = self.begin(x[:, 0])
        states = (
            st.repeat_interleave(2, 0)
            if self.kind == "direct"
            else tuple(v.repeat_interleave(2, 0) for v in st)
        )
        buys = torch.tensor([1, 2], device=x.device).repeat(len(x))
        c, after = self.resume(
            (states, f.repeat_interleave(2, 0)), buys, x[:, 1:].flatten(0, 1)
        )
        predictions = tuple(
            torch.cat((a[:, None], b.reshape(len(x), 2, *a.shape[1:])), 1)
            for a, b in zip(first, after, strict=True)
        )
        return r, c.view(len(x), 2, 5), predictions


def paths(r, c):
    p = r.log_softmax(1)
    later = p[:, 1:, None] + c.log_softmax(2)
    return torch.cat((p[:, :1], later.flatten(1)), 1)


def decide(r, c):
    root = r.argmax(1)
    selected = c.argmax(2).gather(1, (root - 1).clamp_min(0)[:, None])[:, 0]
    return torch.where(root == 0, 0, 1 + 5 * (root - 1) + selected)


def alternatives(values):
    """Four ordered outputs. The grant alone has no effect on the base."""
    if values.ndim != 3 or values.shape[1:] != (3, 4):
        raise ValueError("expected 4 heads per information set")
    base = values[:, :1]
    change = values[:, 1:] - base
    eye = torch.eye(4, dtype=values.dtype, device=values.device)
    selected = F.pad(eye, (0, 0, 1, 0))
    revised = base[:, :, None, :] + change[:, :, None, :] * selected
    return torch.cat((base, revised.flatten(1, 2)), 1)


def continuous(predictions, batch):
    """Differentiable content approximation before clipping and quantization."""
    logits, spectral, delta = predictions
    target = batch["label"][:, None].expand_as(logits)
    hidden = batch["x"][:, :, 256] == 0
    correct = torch.where(
        hidden, ((2 * target - 1) * logits).sigmoid(), torch.ones_like(logits)
    )
    audio_err = (spectral - batch["target_spectral"][:, None]).square().mean((2, 3))
    visual_err = batch["mse"] + (2 * delta * batch["tile_error"] + delta.square()).mean(
        (3, 4)
    )
    image_err = visual_err[:, :, 0]
    movie_err = visual_err[:, :, 1:].mean(2)
    q = torch.stack(
        [
            correct,
            1 / (1 + image_err / 0.0025),
            1 / (1 + audio_err),
            1 / (1 + movie_err / 0.0025),
        ],
        2,
    )
    lang = (
        F.binary_cross_entropy_with_logits(logits, target, reduction="none") * hidden
    ).sum() / hidden.sum().clamp_min(1)
    supervised = (
        lang + 0.5 * audio_err.mean() + 0.5 * torch.log1p(visual_err / 0.0025).mean()
    )
    return q, supervised


def expected_score(r, c, q):
    # Marginalize the generated binary sentence, not its expected quality.
    # For a wrong sentence, the minimum over four quality terms is exactly 0.
    v = alternatives(q)
    p = v[:, :, 0]
    cost = v.new_tensor(FEES)
    wrong = v[:, :, 1:].sum(2) / 8 - cost
    right = wrong + 1 / 8 + v[:, :, 1:].amin(2) / 2
    moment = torch.lerp(torch.exp(-4 * wrong), torch.exp(-4 * right), p)
    avg = (paths(r, c).exp() * moment).sum(1).mean()
    return -0.25 * avg.log()
