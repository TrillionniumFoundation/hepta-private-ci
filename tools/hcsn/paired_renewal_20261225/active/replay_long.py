"""Pure-data checkpoint replay and truncated streaming on a frozen model."""

import json, math, sys, tempfile
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from boundary_lm import AgeModel, serialize, CHECKPOINT
from longer import DIGEST
from byte_net import raw, split, assess, causal
from byte_host import suffix
from byte_direct import stamp
from maturity import confirmation
import maturity


def pack(state):
    return np.concatenate(
        [torch.cat((*v, r), 1).detach().cpu().numpy() for v, r in state], 1
    )


def unpack(buf):
    if buf.ndim != 2 or buf.shape[1] != 672:
        raise ValueError("width")
    parts = []
    for p in torch.from_numpy(buf).chunk(2, -1):
        v = p.split([48] * 5 + [96], 1)
        parts.append((v[:-1], v[-1]))
    return tuple(parts)


def replay(x, net, physical):
    t = stamp()
    p, s, m = net.scan(x, physical=physical)
    cost = stamp() - t
    state = None
    items = []
    chunks = [1, 3, 11, 2, 21, 26]
    saved = []
    with tempfile.TemporaryDirectory() as d:
        for batch in x.split(chunks, 1):
            y, state, packets = net.scan(batch, state, physical)
            saved.append(packets)
            items.append(y)
            # No pickle revival and no cache shared with the next model.
            f = Path(d) / "state.npy"
            np.save(f, pack(state), allow_pickle=False)
            net = AgeModel.read().to(dtype=y.dtype)
            state = unpack(np.load(f, allow_pickle=False))
    err = max(
        float((p - torch.cat(items, 1)).abs().max()),
        float(np.max(abs(pack(s) - pack(state)))),
        *[
            float((m[i] - torch.cat([part[i] for part in saved], 1)).abs().max())
            for i in range(2)
        ],
    )
    return p, dict(
        cold_error=err,
        words=sum(t.numel() for t in m),
        low=min(float(t.min()) for t in m),
        high=max(float(t.max()) for t in m),
        time=cost.tolist(),
    )


def held(path):
    data = Path(path).read_bytes()[700000:831073]
    h = maturity.HELD
    maturity.HELD = DIGEST
    try:
        return confirmation(data, "cpu")
    finally:
        maturity.HELD = h


def gradient(net, x, y):
    net.zero_grad(set_to_none=True)
    x = x[:2, :16]
    y = y[:2, :16]
    p = net.scan(x[:, :6], physical=True)
    q = net.scan(x[:, 6:], p[1], physical=True)
    scores = torch.cat([p[0], q[0]], 1)
    loss = F.cross_entropy(scores.flatten(0, 1), y.flatten())
    g = torch.autograd.grad(loss, tuple(net.parameters()))
    norm = torch.cat([t.flatten() for t in g]).norm()
    if not norm > 0 or not torch.isfinite(norm):
        raise ArithmeticError("gradient")
    with torch.no_grad():
        t = 2.0e-5
        vals = []
        for r in [1, -1]:
            choice = AgeModel.read().double()
            for p, grad in zip(choice.parameters(), g, strict=True):
                p.add_(r * t * grad / norm)
            v = choice.scan(x, physical=True)[0]
            vals.append(float(F.cross_entropy(v.flatten(0, 1), y.flatten())))
        delta = (vals[0] - vals[1]) / (2 * t)
        err = abs(delta / norm.item() - 1)
        if not err < 1.0e-4:
            raise ArithmeticError(err)
    return dict(gradient=norm.item(), fd=delta, relative=err, n=len(y.flatten()))


def main(path):
    torch.set_num_threads(1)
    net = AgeModel.read()
    snap = serialize(net)
    if snap != json.loads(CHECKPOINT.read_text()):
        raise ValueError("checkpoint")
    _, val, test = split(raw(path), "cpu")
    extra = held(path)
    info = dict(
        digest=snap["sha256"],
        seed=1459,
        model="hybrid",
        best=800,
        causal=causal(net, test),
        panels={},
    )
    for k, p in [
        ("validation", val),
        ("test", test),
        ("confirmation", extra),
        ("suffix", suffix(path)),
    ]:
        result = assess(net, p)
        info["panels"][k] = {t: result[t] for t in ["correct", "bpb", "n"]}
        print(k, result["bpb"], flush=True)
    x, y = [q[:8] for q in extra]
    with torch.no_grad():
        reference = net(x)
        a, info["coordinate"] = replay(x, net, False)
        net.double()
        b, info["physical"] = replay(x, net, True)
        info["comparisons"] = {}
        for name, item in [("coordinate", a), ("physical", b)]:
            info["comparisons"][name] = dict(
                max=float((item - reference).abs().max()),
                changed=int((item.argmax(-1) != reference.argmax(-1)).sum()),
                bpb=float(
                    F.cross_entropy(item.flatten(0, 1), y.flatten()) / math.log(2)
                ),
            )
        if (
            info["physical"]["cold_error"] > 1.0e-9
            or info["coordinate"]["cold_error"] > 5.0e-5
        ):
            raise ArithmeticError("cold replay")
    info["gradient"] = gradient(net, x, y)
    return info


if __name__ == "__main__":
    data = main(sys.argv[1])
    Path("replay_long.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
