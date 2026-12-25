"""A differentiable delayed boundary network, with an exact shortcut for one-hot input."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import argparse
import numpy as np
import torch
from torch import nn
import restart_wire as wire
import restart_compile as model

VOCAB = (
    bytes((10, 32, 33, 36, 38, 39, 44, 45, 46, 51, 58, 59, 63))
    + bytes(range(65, 91))
    + bytes(range(97, 123))
)
DEFAULT = Path(__file__).with_name("boundary8.hxb")
HASH = "e59f930ce22c2e70e3c1a4f50e3a92e4a9354cb3fdfd45d00c1866eddad976e4"
DIST = 0.003


def load():
    raw = DEFAULT.read_bytes()
    if sha256(raw).hexdigest() != HASH:
        raise ValueError("unexpected network image")
    return model.unpack(raw)


@dataclass
class State:
    history: torch.Tensor
    drive: torch.Tensor
    recovery: torch.Tensor


def messages(d):
    t, _, b, *_ = wire.constants()
    a = 0.007 + 0.013 * torch.tanh(d)
    return t.base + t.slope * wire.reserve(a), t.base + t.slope * wire.reserve(a - DIST)


def read(up, down):
    t, _, b, *_ = wire.constants()
    return (up - down) * ((1 - b) / (t.slope * DIST))


class BoundaryLM(nn.Module):
    """The affine readout receives price pairs. The feedback has no other route to it."""

    def __init__(self, net=None):
        super().__init__()
        bias, layers = load() if net is None else net
        lag = []
        unit = []
        choices = []
        symbols = []
        first = 0
        for h, layer in enumerate(layers, 1):
            row = np.zeros((len(layer.key), 4), np.int64)
            for j in range(h):
                row[:, j] = 1 + layer.key // (65**j) % 65
            lag.append(row)
            i, s = np.nonzero(layer.keep)
            unit.append(i + first)
            choices.append(layer.weight[i, s])
            symbols.append(s)
            first += len(layer.key)
        self.register_buffer("lookup", torch.as_tensor(np.vstack(lag)))
        self.register_buffer("rows", torch.as_tensor(np.concatenate(unit)))
        self.register_buffer("columns", torch.as_tensor(np.concatenate(symbols)))
        self.bias = nn.Parameter(torch.as_tensor(bias.copy()))
        self.values = nn.Parameter(torch.as_tensor(np.concatenate(choices)))
        # Expose the two gains for sensitivity analysis. The pinned network uses the nominal values.
        self.gains = nn.Parameter(torch.tensor([0.24, 0.25], dtype=torch.double))

    def start(self, x):
        n = len(x)
        blank = x.new_zeros(n, len(self.lookup))
        return State(x.new_zeros(n, 3, 65), blank, blank)

    def project(self, g):
        out = self.bias.expand(len(g), -1)
        return torch.index_add(out, 1, self.columns, g.index_select(1, self.rows) * self.values)

    def match(self, u, state):
        history = torch.cat([u[:, None, :], state.history], dim=1)
        # Sentinel lane 0 always matches an unused delay, padding before a run is all zero.
        full = torch.cat([u.new_ones((len(u), 4, 1)), history], dim=2)
        score = 0.5
        for j in range(4):
            score = score - (1.0 - full[:, j].index_select(1, self.lookup[:, j]))
        return score, history[:, :3]

    def step(self, u, state):
        score, prefix = self.match(u, state)
        up, down = messages(4 * score + state.drive)
        call, put = wire.channels(up)
        recovery = 0.875 * state.recovery + 0.125 * call
        h = self.gains[0] * put - self.gains[1] * recovery
        return self.project(read(up, down)), State(prefix, h, recovery)

    def forward(self, x, state=None):
        if x.ndim != 3 or x.shape[-1] != 65 or min(x.shape) < 1 or x.dtype != torch.double:
            raise ValueError("expected nonempty B x T x 65 float64")
        if not bool(torch.isfinite(x).all()):
            raise ValueError("non-finite input")
        if state is None:
            state = self.start(x)
        elif (
            state.drive.shape != (len(x), len(self.lookup))
            or state.recovery.shape != state.drive.shape
            or state.history.shape != (len(x), 3, 65)
        ):
            raise ValueError("incompatible continuation state")
        result = []
        for tok in x.unbind(1):
            y, state = self.step(tok, state)
            result.append(y)
        return torch.stack(result, 1), state


def encode(text):
    if not text:
        raise ValueError("supply a nonempty prefix")
    try:
        return np.array([[VOCAB.index(a) for a in text.encode("ascii")]])
    except (UnicodeError, ValueError) as e:
        raise ValueError("prefix contains an unknown training symbol") from e


def main():
    p = argparse.ArgumentParser()
    p.add_argument("prefix")
    p.add_argument("--dense", action="store_true")
    p.add_argument("--top", type=int, default=5)
    args = p.parse_args()
    if not 1 <= args.top <= 65:
        p.error("choose a number between 1 and 65")
    x = encode(args.prefix)
    net = load()
    if args.dense:
        torch.set_num_threads(1)
        with torch.no_grad():
            y, _ = BoundaryLM(net)(torch.from_numpy(np.eye(65)[x]))
            q = y[0, -1].softmax(-1).numpy()
    else:
        q = model.symbolic(net, x[:, -4:])[-1]
    for i in np.argsort(-q)[: args.top]:
        print(repr(chr(VOCAB[i])), float(q[i]))


if __name__ == "__main__":
    main()
