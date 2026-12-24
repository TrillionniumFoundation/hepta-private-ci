"""End-to-end checks for the user-facing BP-free writer and the observable channels."""

from dataclasses import asdict
from hashlib import sha256
import json
import sys
import time

import torch
from torch import nn
from torch.nn.functional import one_hot

from hepta_flow import HeptaContinuousSpiking
from program_flow import propose, _head


def digest(tensor):
    return sha256(tensor.detach().contiguous().cpu().numpy().tobytes()).hexdigest()


def fingerprint(m):
    return [digest(p) for p in m.state_dict().values()]


def panels():
    from holdout import arrays
    from fusion import data, join, ALL
    from datasets import load
    from quality import sensors

    x, y, e, z, key = load("digits")
    yield "digits", key, x, y, e, z, {"test": torch.ones(len(z), dtype=torch.bool)}
    x, y, e, z, key, _ = sensors()
    scale, center = torch.std_mean(x, (0, 1), correction=0)
    x, e = [(p - center) / scale.clamp_min(1e-4) for p in (x, e)]
    yield "motion", key, x, y, e, z, {"test": torch.ones(len(z), dtype=torch.bool)}
    a, y, _, g, _, _ = data()
    r = arrays()
    assert torch.equal(r["tr"], join(a, ALL)[g == 0])
    e = torch.cat([join(a, ALL)[g >= 2], r["new"]])
    z = torch.cat([y[g >= 2], r["z"]])
    groups = torch.cat([g[g >= 2], r["v"]])
    assert groups.bincount().tolist() == [0, 0, 684, 226]
    yield "av", r["inputs"], r["tr"], r["y"], e, z, {"actor": groups == 2, "script": groups == 3}


def score(logits, z, masks):
    p = logits.argmax(-1)
    return dict(
        pred=digest(p.to(torch.uint8)),
        count={k: int((p[t] == z[t]).sum()) for k, t in masks.items()},
    )


def readout(h, v, Y, z, masks):
    head = nn.Linear(h.shape[1] * h.shape[2], Y.shape[1], dtype=h.dtype)
    residual, err = _head(head, h, Y, 0.005)
    assert residual < 1e-8 and err < 1e-3
    return score(head(v.flatten(1)), z, masks)


def capture(m, x):
    keys = ("message", "boundary", "first_passage", "call", "put")
    rows = [m.stream(t)[-1] for t in x.split(256)]
    return {k: torch.cat([getattr(r, k) for r in rows]) for k in keys}


@torch.no_grad()
def run(name, key, x, y, e, z, masks):
    n = int(y.max()) + 1
    Y = one_hot(y, n).double()
    out = dict(
        source=key,
        shape=list(x.shape),
        samples={k: int(t.sum()) for k, t in masks.items()},
        baseline=readout(x, e, Y, z, masks),
        experiments=[],
    )
    for s in [11, 37, 83, 127, 211]:
        torch.manual_seed(s)
        m = HeptaContinuousSpiking(x.size(-1), n)
        before = fingerprint(m)
        original = m(e[:32])
        for frozen in [True, False]:
            start = time.process_time()
            p, info = propose(m, x, y, seed=s, readout_only=frozen)
            elapsed = time.process_time() - start
            assert fingerprint(m) == before and torch.equal(m(e[:32]), original)
            assert torch.equal(p.contract_logit, m.contract_logit)
            assert all(
                torch.equal(u, v) == frozen
                for u, v in zip(m.blocks.parameters(), p.blocks.parameters(), strict=True)
            )
            assert not any(a.grad is not None for a in p.parameters())
            tr, ev = capture(p, x), capture(p, e)
            diag = {k: readout(tr[k], ev[k], Y, z, masks) for k in tr}
            actual = score(p.head(ev["message"].flatten(1)), z, masks)
            assert diag["message"] == actual
            first = p.stream(e[:32, :3])
            last = p.stream(e[:32, 3:], tuple(layer.state for layer in first))
            all_frames = torch.cat((first[-1].message, last[-1].message), 1)
            torch.testing.assert_close(p.head(all_frames.flatten(1)), p(e[:32]), rtol=0, atol=0)
            ablate = {}
            if name == "av":
                for mode in ("A", "I", "V", "T", "AV"):
                    q = torch.cat(
                        [
                            t if k in mode else torch.zeros_like(t)
                            for k, t in zip("AIVT", e.split([36, 41, 32, 27], -1), strict=True)
                        ],
                        2,
                    )
                    pred = torch.cat([p(t) for t in q.split(256)])
                    ablate[mode] = score(pred, z, masks)
            out["experiments"].append(
                dict(
                    seed=s,
                    readout_only=frozen,
                    fit=asdict(info),
                    cpu=elapsed,
                    readouts=diag,
                    masked=ablate,
                )
            )
            print(name, s, frozen, actual["count"], round(elapsed, 3), file=sys.stderr, flush=True)
    return out


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    print(json.dumps({data[0]: run(*data) for data in panels()}, indent=2, allow_nan=False))
