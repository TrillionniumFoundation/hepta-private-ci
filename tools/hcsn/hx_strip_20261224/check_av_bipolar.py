"""Exercise both continuous key encoders and the positive-feedback write cell."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from av_bipolar import AVBipolarMemory
from check_av_boundary import synthetic
import roll_switch as sw
import roll_channel as ch


def archived():
    item = sw.read("roll_bipolar")
    w = np.array(item["matrix"], dtype="<f8")
    assert sha256(w.tobytes()).hexdigest() == item["weights"]
    ref = ch.read()[item["name"]]["write"]
    assert item["option"] == ref["option"]
    assert item["reference_error"] < 1e-10 and item["residual"] < 1e-10
    assert abs(item["validation"] - ref["val"]) < 1e-10
    rows = sw.read("av_bipolar")
    assert rows["rows"]["float32"]["digest"] == rows["rows"]["float64"]["digest"]
    assert rows["max_score_error"] < 1e-10
    delay = sw.read("roll_channel_write_bipolar")
    for dtype, x in rows["rows"].items():
        assert x["changed"] == [0, 0]
        assert x["correct"] == [
            [sum(delay[p][d]["strong_4096"]) for d in sw.DIRECTIONS] for p in ("1", "64")
        ]


def stream():
    r = torch.Generator().manual_seed(488)
    for dtype in (torch.float32, torch.float64):
        a = torch.randn(4, 19, 11, generator=r, dtype=dtype, requires_grad=True)
        enc = AVBipolarMemory.encode_key
        y, h = enc(a)
        state = None
        outputs = []
        for part in a.split((1, 5, 3, 10), 1):
            v, state = enc(part, state)
            outputs.append(v)
        joint = torch.cat(outputs, 1)
        for v, w in zip([y, *h], [joint, *state]):
            torch.testing.assert_close(v, w)
        z = enc(-a)[0]
        torch.testing.assert_close(y, -z)
        probe = torch.randn(y.shape, generator=r, dtype=dtype)

        def grad(out):
            return torch.autograd.grad((out * probe).sum(), a)[0]

        torch.testing.assert_close(grad(y), grad(joint))
        try:
            enc(a, (h[0] * 0 + 1, h[1], h[2]))
        except ValueError:
            pass
        else:
            raise AssertionError("inadmissible queue")


@torch.no_grad()
def deployment():
    raw, g, _, truth = ch.material()
    ok = g > 1
    net = AVBipolarMemory()
    views = [torch.from_numpy(z[168:][ok]) for z in raw]
    ref = np.load(ch.cache("bipolar_4", "write"), allow_pickle=False)
    assert sha256(ref.tobytes()).hexdigest() == ch.read()["bipolar_4"]["write"]["digest"]
    err = float(np.max(abs(ref - net.matrix(*views).numpy())))
    assert err < 1e-10
    old, new = sw.payload(int(ok.sum()))
    goal = truth[:, ok] @ new
    noise = np.random.default_rng(3648).uniform(-0.2, 0.2, (4104, *goal.shape))
    delay = sw.read("roll_channel_write_bipolar")
    rows = {}
    for dtype in ("float64", "float32"):
        net.to(getattr(torch, dtype))
        bits = []
        for p in (1, 64):
            pair = []
            for i, d in enumerate(sw.DIRECTIONS):
                n = torch.from_numpy(noise[:, i].transpose(1, 0, 2, 3))
                a, b = [torch.from_numpy(s[i]) for s in (old, new)]
                y, z, j = net(*views, a, b, n, power=p, direction=d)
                assert y.abs().max() <= 1 and j.min() >= 0 and j.max() <= 0.25
                hit = y.numpy() > 0
                pair.append(hit)
                correct = (hit == (goal[i] > 0)).all(-1).sum(-1)
                if dtype == "float64":
                    assert correct.tolist() == delay[str(p)][d]["strong_4096"]
                print(dtype, p, d, int(correct.sum()), float(y.abs().min()), flush=True)
            bits.append(pair)
        bits = np.array(bits)
        if dtype == "float64":
            baseline = bits
        stamp = sha256(bits.tobytes()).hexdigest()
        delta = (bits != baseline).any(-1).sum((1, 2, 3))
        correct = (bits == (goal > 0)).all(-1).sum((2, 3))
        rows[dtype] = dict(digest=stamp, changed=delta.tolist(), correct=correct.tolist())
    return dict(max_score_error=err, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", action="store_true")
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    stream()
    synthetic(AVBipolarMemory)
    if args.data:
        rows = deployment()
        print(rows)
        if args.save:
            args.save.write_text(json.dumps(rows, allow_nan=False) + "\n")
        else:
            assert rows == sw.read("av_bipolar")
    archived()
