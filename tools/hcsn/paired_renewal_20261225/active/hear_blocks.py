"""Choose atomically all eight times and both wires of a population by ridge gain."""

import time
import torch
import torch.nn.functional as F
from hearing import Hear, all_features
from hear_search import basis, readout
from write import set_weights


def select(pairs, labels, retain, reg=0.01, independent=False, verify=False):
    # Shape is samples, candidates, public coordinates per candidate.
    n, p, k = pairs.shape
    if not 0 < retain <= p or not reg > 0:
        raise ValueError("selection")
    # Recover training covariance from double-precision moments, at most 512 rows live.
    y = labels.double() - labels.double().mean(0)
    g = torch.zeros(p * k, p * k, dtype=torch.float64)
    h = torch.zeros(p * k, y.shape[-1], dtype=torch.float64)
    mu = torch.zeros(p * k, dtype=torch.float64)
    for piece, target in zip(pairs.split(512), y.split(512), strict=True):
        part = piece.flatten(1).double()
        mu += part.sum(0)
        g.addmm_(part.T, part)
        h.addmm_(part.T, target)
    mu.div_(n)
    g.div_(n).addr_(mu, mu, alpha=-1)
    sd = g.diagonal().clamp_min(1.0e-4).sqrt()
    g.div_(sd[:, None]).div_(sd)
    g.diagonal().add_(reg)
    h.div_(n).div_(sd[:, None])
    if verify:
        direct = pairs[:512].flatten(1).double()
        if not torch.isfinite(direct).all():
            raise ArithmeticError("feature")
        for start in range(0, p * k, 320):
            z = (
                pairs.flatten(1)[:, start : start + 320].double()
                - mu[start : start + 320]
            ) / sd[start : start + 320]
            test = z.T @ z / n + reg * torch.eye(z.shape[1], dtype=torch.float64)
            torch.testing.assert_close(
                test,
                g[start : start + 320, start : start + 320],
                atol=2e-10,
                rtol=2e-10,
            )
            torch.testing.assert_close(
                z.T @ y / n, h[start : start + 320], atol=2e-10, rtol=2e-10
            )
        del z, direct
    if verify:
        fullg, fullh = g.clone(), h.clone()
    ids = torch.arange(p)
    cols = torch.arange(p * k).reshape(p, k)
    kept = []
    scores = []
    gap = 0.0

    def gain(g, h):
        idx = torch.arange(len(g) // k)
        block = g.view(len(idx), k, len(idx), k)[idx, :, idx, :]
        rhs = h.view(len(idx), k, -1)
        w = torch.cholesky_solve(rhs, torch.linalg.cholesky(block))
        return (rhs * w).sum((1, 2))

    if independent:
        direct = gain(g, h)
        top = torch.argsort(direct, descending=True, stable=True)[:retain]
        return top.tolist(), direct[top].tolist(), None
    for step in range(retain):
        score = gain(g, h)
        j = int(score.argmax())
        value = float(score[j])
        if not torch.isfinite(score).all() or value < -1e-9:
            raise ArithmeticError("nonpositive definite")
        kept.append(int(ids[j]))
        scores.append(value)
        if verify and step in [0, 1, 5, 19, 39, retain - 1]:
            idx = cols[kept].flatten()
            A = fullg[idx][:, idx]
            B = fullh[idx]
            exact = float((B * torch.linalg.solve(A, B)).sum())
            gap = max(gap, abs(sum(scores) - exact))
        if step + 1 == retain:
            break
        # Move the accepted block to the last position, then truncate.
        if j != len(ids) - 1:
            a = torch.arange(j * k, (j + 1) * k)
            b = torch.arange(len(g) - k, len(g))
            f = torch.cat([a, b])
            r = torch.cat([b, a])
            h[f] = h[r]
            g[f] = g[r]
            g[:, f] = g[:, r]
            ids[j] = ids[-1]
        ids = ids[:-1]
        L = torch.linalg.cholesky(g[-k:, -k:])
        U = torch.linalg.solve_triangular(L, g[-k:, :-k], upper=False)
        J = torch.linalg.solve_triangular(L, h[-k:], upper=False)
        g = g[:-k, :-k]
        g.addmm_(U.T, U, alpha=-1)
        h = h[:-k]
        h.addmm_(U.T, J, alpha=-1)
    if gap > 1e-8:
        raise ArithmeticError("Schur mismatch")
    return kept, scores, gap if verify else None


@torch.inference_mode()
def write(model, tr, val, method, gain, verify=False):
    start = time.perf_counter()
    x, t = tr
    if method in ("time", "space"):
        set_weights(model.proj, basis(x, t, method, gain))
        return readout(model, tr, val, start)
    if method == "linear":
        return readout(model, tr, val, start)
    if method not in ("group", "independent"):
        raise ValueError(method)
    banks = []
    pooled = torch.empty(len(x), 120, 16)
    for pos, kind in enumerate(["time", "space"]):
        m = Hear("pair", 0)
        bank = basis(x, t, kind, gain)
        banks.append(bank)
        set_weights(m.proj, bank)
        feat = all_features(m.encode, x).reshape(-1, 8, 2, 60).permute(0, 3, 1, 2)
        pooled[:, 60 * pos : 60 * (pos + 1)] = feat.flatten(2)
        del feat
    mid = time.perf_counter()
    idx, history, err = select(
        pooled,
        F.one_hot(t, 20),
        60,
        reg=0.01,
        independent=method == "independent",
        verify=verify,
    )
    end = time.perf_counter()
    set_weights(model.proj, torch.cat(banks, 1)[:, idx])
    z = pooled[:, idx].reshape(len(x), 60, 8, 2).permute(0, 2, 3, 1).flatten(1)
    if verify:
        torch.testing.assert_close(
            z[:768], all_features(model.encode, x[:768]), atol=3e-5, rtol=1e-4
        )
    return dict(
        selected=idx,
        gains=history,
        check=err,
        candidates=mid - start,
        selection=end - mid,
        **readout(model, tr, val, start, z),
    )


if __name__ == "__main__":
    import sys
    import json
    from pathlib import Path
    from hear_search import load, inputs

    torch.set_num_threads(1)
    tr, val = inputs(load(sys.argv[1]), "smooth")
    out = {}
    for name in ["group", "independent"]:
        z = write(Hear("pair", 113), tr, val, name, 0.45, True)
        print(name, z["hit"], z["check"], z["seconds"], z["selection"], flush=True)
        out[name] = z
    Path("block_dev.json").write_text(json.dumps(out, indent=2) + "\n")
