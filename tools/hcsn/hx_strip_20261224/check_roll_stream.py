"""Check window resets, streaming pooling and exact BP through unaligned input chunks."""

import argparse
import json
from pathlib import Path
import torch

from roll_stream import activity_model, RollingNetwork


def stream(net, x, chunks):
    state = None
    out = []
    for block in x.split(chunks, dim=1):
        scores, state = net.stream(block, state)
        out.append(scores)
    assert state is None
    return torch.cat(out, 1)


def batch(net, x):
    length = net.frames * net.segments
    return torch.stack([net(block) for block in x.split(length, dim=1)], 1)


def check(compiled):
    torch.manual_seed(9284)
    torch.set_num_threads(1)
    net = RollingNetwork(3, 5, 3, 4, frames=5, segments=3, compiled=compiled)
    if not compiled:
        net.double()
    x = torch.randn((2, 45, 3), dtype=net.center.dtype, requires_grad=True)
    y = batch(net, x)
    z = stream(net, x, [4, 13, 2, 7, 19])
    readout = torch.randn_like(y)
    params = [x, *net.parameters()]
    g, h = [torch.autograd.grad(r, params, readout) for r in (y, z)]
    gradient = max(float((a - b).abs().max()) for a, b in zip(g, h))
    path = float((y - z).abs().max().detach())
    assert max(gradient, path) < (5e-4 if compiled else 5e-11)
    with torch.no_grad():
        a, last = net.encode(x)
        first, s = net.encode(x[:, :23])
        second, t = net.encode(x[:, 23:], s)
        drift = float((torch.cat([first, second], 1) - a).abs().max())
        assert drift < (5e-6 if compiled else 5e-13)
        assert all(torch.allclose(p, q, atol=1e-6) for p, q in zip(t, last))
        ready, c = net.stream(x[:, :14])
        assert ready.shape == (2, 0, 4) and c.count == 4 and c.segment == 2
        finished, c = net.stream(x[:, 14:15], c)
        assert c is None and finished.shape == (2, 1, 4)
        try:
            net.stream(x[:1, :1], net.stream(x[:, :1])[1])
            raise AssertionError("batch mismatch accepted")
        except ValueError:
            pass
        net = activity_model(compiled=compiled)
        raw = torch.randn(3, 256, 6)
        pred = batch(net, raw)
        actual = stream(net, raw, [1, 30, 98, 12, 115])
        assert torch.allclose(pred, actual, atol=3e-5)
    return dict(compiled=compiled, logit=path, gradient=gradient, encoder=drift)


@torch.no_grad()
def real():
    from quality import sensors

    _, _, x, y, _, _ = sensors(raw_frames=True)
    m = activity_model(compiled=True)
    reference = activity_model()
    outputs = []
    outputs.append(torch.cat([m(z) for z in x.split(128)]))
    outputs.append(torch.cat([stream(m, z, [1, 7, 23, 41, 56])[:, 0] for z in x.split(128)]))
    outputs.append(torch.cat([stream(m, z, 1)[:, 0] for z in x.split(512)]))
    # Exercise many resets in a single stream. The user order is fixed.
    outputs.append(torch.cat([stream(m, z.reshape(1, -1, 6), 93)[0] for z in x.split(96)]))
    outputs.append(torch.cat([reference(z) for z in x.split(512)]))
    teacher = json.loads(Path("roll_spatial_roll_1_log.json").read_text())
    original = torch.tensor(list(map(int, teacher["guesses"])))
    rows = []
    for scores in outputs:
        guess = scores.argmax(1)
        rows.append(
            dict(
                right=int((guess == y).sum()),
                flips=int((guess != original).sum()),
                max_logit=float((scores - outputs[0]).abs().max()),
            )
        )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    p.add_argument("--har", action="store_true")
    args = p.parse_args()
    result = {"reference": check(False)}
    if args.native:
        result["native"] = check(True)
    if args.har:
        result["activity"] = real()
    print(json.dumps(result, indent=2, allow_nan=False))
