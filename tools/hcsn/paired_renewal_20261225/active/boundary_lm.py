"""Stateful, differentiable HCSN predictor. Shape [batch,time], cold start per window."""

from pathlib import Path
import base64, hashlib, json
import numpy as np
import torch
from torch.autograd.function import once_differentiable
from paired import speed
from quotes import velocity, boundary, Q0, DQ
from age_bounds import direct, stream, inverse
from maturity import Cohorts

ORDER = tuple(
    n + "." + k
    for n in ("input", "one", "two", "head")
    for k in (["weight"] if n == "input" else ["weight", "bias"])
)
FORMAT = "HCSN-AGE3-ASCII-1"
SIZE = 25568
CHECKPOINT = Path(__file__).with_name("hybrid_1459.json")


class Liquid(torch.autograd.Function):
    """Invert a physical quote. The exact implicit Jacobian replaces bisection AD."""

    @staticmethod
    def forward(ctx, price):
        if not price.is_floating_point() or price.dtype != torch.float64:
            raise TypeError("fp64 quote required")
        edges = boundary(price.new_tensor([Q0 - DQ, Q0 + DQ]))
        if not bool(torch.isfinite(price).all()) or bool(
            ((price < edges[0] - 1.0e-13) | (price > edges[1] + 1.0e-13)).any()
        ):
            raise ValueError("quote range")
        y = inverse(price)
        ctx.save_for_backward(y)
        return y

    @staticmethod
    @once_differentiable
    def backward(ctx, g):
        (y,) = ctx.saved_tensors
        with torch.enable_grad():
            v = y.detach().requires_grad_(True)
            quotes = boundary(Q0 + DQ * v)
            slope = torch.autograd.grad(quotes, v, torch.ones_like(v))[0]
        if not bool((slope > 0).all()):
            raise ArithmeticError("quote monotonicity")
        return g / slope


def serialize(net):
    if net.receiver_kind != "hybrid":
        raise ValueError("wrong circuit")
    p = dict(net.named_parameters())
    if set(p) != set(ORDER):
        raise ValueError("parameter names")
    data = b"".join(
        p[key].detach().cpu().numpy().astype("<f4").tobytes() for key in ORDER
    )
    if len(data) != 4 * SIZE:
        raise ValueError("wrong size")
    return dict(
        format=FORMAT,
        weights=SIZE,
        sha256=hashlib.sha256(data).hexdigest(),
        data=base64.b64encode(data).decode("ascii"),
    )


class AgeModel(Cohorts):
    def __init__(self, mode="hybrid"):
        if mode not in ("hybrid", "cross", "maturity", "split"):
            raise ValueError("unsupported receiver")
        super().__init__(mode)

    @classmethod
    def read(cls, path=CHECKPOINT):
        if Path(path).stat().st_size > 145000:
            raise ValueError("size")
        doc = json.loads(Path(path).read_text())
        if doc["format"] != FORMAT or doc["weights"] != SIZE:
            raise ValueError("header")
        data = base64.b64decode(doc["data"], validate=True)
        if len(data) != 4 * SIZE or hashlib.sha256(data).hexdigest() != doc["sha256"]:
            raise ValueError("weights")
        weights = torch.from_numpy(np.frombuffer(data, "<f4").copy())
        if not torch.isfinite(weights).all():
            raise ValueError("non-finite")
        net = cls()
        params = dict(net.named_parameters())
        start = 0
        with torch.no_grad():
            for key in ORDER:
                u = params[key]
                stop = start + u.numel()
                u.copy_(weights[start:stop].view_as(u))
                start = stop
            if stop != SIZE:
                raise ValueError("incomplete")
        return net.eval()

    def scan(self, tokens, state=None, physical=False):
        """Two state slots per layer. The only interlayer messages are the quotes."""
        if (
            tokens.ndim != 2
            or not tokens.size(0)
            or not tokens.size(1)
            or tokens.dtype != torch.long
        ):
            raise ValueError("nonempty [batch,time] int64 required")
        if physical and self.input.weight.dtype != torch.float64:
            raise TypeError("use .double() for physical quotes")
        x = self.input(tokens)
        if state is None:
            state = [(None, None), (None, None)]
        if len(state) != 2:
            raise ValueError("two layers")
        messages = []
        saved = []
        for (transmitter, receiver_memory), projection in zip(
            state, (self.one, self.two), strict=True
        ):
            if (transmitter is None) != (receiver_memory is None):
                raise ValueError("partial state")
            if transmitter is not None:
                if len(transmitter) != 5:
                    raise ValueError("state length")
                for a, d in zip(
                    (*transmitter, receiver_memory),
                    (48, 48, 48, 48, 48, 96),
                    strict=True,
                ):
                    if (
                        a.shape != (len(x), d)
                        or a.dtype != x.dtype
                        or a.device != x.device
                    ):
                        raise ValueError("state")
            drive = projection(x)
            v = (
                velocity(drive, drive.new_tensor(Q0))
                if physical
                else speed(drive, self.table)
            )
            message, s = direct(v, transmitter, self.receiver_kind, physical)
            messages.append(message)
            coordinate = Liquid.apply(message) if physical else message
            x, previous = stream(coordinate, receiver_memory, mode=self.receiver_kind)
            saved.append((s, previous))
        return self.head(x), tuple(saved), tuple(messages)
