"""Screen decisions using interval propagation over all possible assignments of uncertain draws."""

import argparse
import ctypes as ct
from pathlib import Path
import json
import numpy as np
import torch
from renewal_shd import layer, scores, tensor, stamp
import renewal_reload as r
import renewal_hia as h


def build(path):
    lib = h.setup(h.interface(path, "guard"))
    d = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
    out = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
    idx = np.ctypeslib.ndpointer(dtype=np.int32, flags=("C_CONTIGUOUS", "ALIGNED"))
    ev = np.ctypeslib.ndpointer(dtype=np.uint32, flags=("C_CONTIGUOUS", "ALIGNED"))
    lib.interval.argtypes = [d, d, d, ev, out, *[ct.c_int] * 4, ct.c_uint64]
    lib.replay.argtypes = [d, out, idx, *[ct.c_int] * 5, ct.c_uint64]
    return lib


def mean_radius(du):
    b, a = np.zeros((2, du.shape[1]))
    bound = []
    for v in du:
        d = v + 0.35 * b
        b, a = (
            0.25 * b + (0.466 + 0.1875 * 0.75) * d + 0.1875 * a + 5.77e-7,
            0.75 * d + 0.5 * a + 3.33e-7,
        )
        bound.append(6 * b)
    return np.stack(bound)


def screen(lib, u, y, du, events, n, seed, w, p):
    t, m, width = u.shape
    assert u.shape == y.shape == events.shape and du.shape == (t, width) and (t, width) == (8, 24)
    if n:
        radius = np.empty_like(u)
        code = lib.interval(u, y, du, events, radius, width, m, t, n, seed)
        assert code == 0
    else:
        radius = np.tile(mean_radius(du)[:, None, :], (1, m, 1))
    # Nearest competitor is insufficient when different classes have different radii.
    B = tensor(radius).flatten(1)
    dist = torch.einsum("nd,kdc->knc", B, w.abs()) + 1e-9
    arg = p.argmax(2, keepdim=True)
    position = torch.arange(20)[None, None, :] == arg
    other = (p + dist).masked_fill(position, -torch.inf).amax(2, keepdim=True)
    bad = ((p - dist).gather(2, arg) <= other).squeeze(2)
    return bad, radius, dist


def subset(lib, first, net, n, seed, indices, w, b):
    idx = np.flatnonzero(indices.numpy()).astype(np.int32)
    if not len(idx):
        return None
    u = np.ascontiguousarray(first[:, idx])
    x = h.roll(lib, u, 0, 0, seed)[0]
    v = layer(net.blocks[1], tensor(x), net.offset)
    if n:
        out = np.empty_like(v)
        assert lib.replay(v, out, idx, len(idx), first.shape[1], 24, 8, n, seed) == 0
    else:
        out = h.roll(lib, v, 0, 0, seed)[0]
    return scores(out, w, b)


@torch.no_grad()
def run(lib, row, root, cache, record):
    _, _, x, y, _ = r.data(root, row["split"], row["index"])
    net = r.restore(row, cache).double()
    first = layer(net.blocks[0], x.double(), net.offset)
    seed = 72311 + row["seed"] * 173
    u0, u1 = [
        layer(net.blocks[1], tensor(h.roll(lib, first, 0, mode, seed)[0]), net.offset)
        for mode in (0, 1)
    ]
    delta = mean_radius(np.zeros((8, 24)))
    du = np.ascontiguousarray(delta @ np.abs(net.blocks[1].weight.numpy()).T + 1e-11)
    assert np.all(np.abs(u1 - u0) <= du[:, None])
    cases = []
    for j, n in enumerate([0, 4, 32, 256]):
        w, b = (t[[0, 6]] for t in r.weights(row, row["cases"][max(j - 1, 0)], cache))
        o, e, _ = h.roll(lib, u1, n, 1, seed + n)
        p = scores(o, w, b)
        (bad, radius, bound), elapsed = stamp(screen, lib, u1, o, du, e, n, seed + n, w, p)
        selected = bad.any(0)
        alt, extra = stamp(subset, lib, first, net, n, seed + n, selected, w, b)
        final = p.argmax(2)
        if alt is not None:
            final[:, selected] = alt.argmax(2)
        # All reference work below this point is for audit only.
        f, fe, _ = h.roll(lib, u0, n, 0, seed + n)
        fp = scores(f, w, b)
        assert torch.equal(final, fp.argmax(2))
        if alt is not None:
            assert (alt - fp[:, selected]).abs().max() < 1e-9
        case = record["cases"][j]
        assert [r.a.fingerprint(t.argmax(2).byte()) for t in (fp, p)] == case["predictions"]
        ratio = float(np.max(np.abs(o - f) / radius))
        rate = float(((p - fp).abs() / bound).max())
        assert max(ratio, rate) <= 1
        ambiguous = (radius > 0.003).any((0, 2))
        assert not np.any((e != fe).any((0, 2)) & ~ambiguous)
        lost = []
        for k, i in torch.nonzero(p.argmax(2) != fp.argmax(2)).tolist():

            def point(q):
                v, t = q[k, i].topk(2)
                return [t.tolist(), float(v[0] - v[1])]

            lost.append(
                dict(
                    head=k,
                    index=i,
                    label=int(y[i]),
                    fixed=point(p),
                    double=point(fp),
                    flagged=bool(bad[k, i]),
                    event=bool(np.any(e[:, i] != fe[:, i])),
                )
            )
        cases.append(
            dict(
                n=n,
                ambiguous=int(ambiguous.sum()),
                risk=bad.sum(1).tolist(),
                subset=int(selected.sum()),
                lost=lost,
                signal=ratio,
                score=rate,
                final=r.a.fingerprint(final.byte()),
                seconds=[elapsed, extra],
            )
        )
    return dict(id=r.record(row), test=len(y), cases=cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("root", "cache", "records", "object", "dest"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    lib = build(args.object)
    prior = {z["id"]: z for z in json.loads((args.records / "renewal_shd.json").read_text())}
    result = []
    for i in range(5):
        for row in r.load_rows(args.records, i):
            a = run(lib, row, args.root, args.cache, prior[r.record(row)])
            print(a["id"], [v["subset"] for v in a["cases"]], flush=True)
            result.append(a)
            args.dest.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
