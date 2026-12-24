"""Change only the labels used in the first projection. Refit real-label controls."""

import json
import sys
import tempfile
from pathlib import Path
from statistics import mean
import torch
from torch.nn.functional import one_hot
from flow_bench import score, panels, readout
from hepta_flow import BoundaryFlow
from program_flow import _axes
from smooth_package import build_smooth

SEEDS = (11, 37, 83, 127, 211)
RIDGE = 0.005


def linear(h, v, Y):
    # A scalar rescaling, and an unpenalized bias, preserve orthogonal invariance.
    x = h.flatten(1)
    m = x.mean(0)
    scale = (x - m).square().mean().sqrt().clamp_min(1e-3)
    X = (x - m) / scale
    freq = Y.mean(0)
    gram = X.T @ X / len(X)
    gram.diagonal().add_(RIDGE)
    beta = torch.cholesky_solve(X.T @ (Y - freq) / len(X), torch.linalg.cholesky(gram))
    return freq + ((v.flatten(1) - m) / scale) @ beta


def relative(a, b):
    return float((a - b).norm() / b.norm().clamp_min(1e-12))


def axes(x, y, width, seed):
    gen = lambda n: torch.Generator().manual_seed(n)
    perm = torch.randperm(len(y), generator=gen(6000 + seed))
    W, a = _axes(x, y, width, RIDGE, gen(seed))
    U, b = _axes(x, y[perm], width, RIDGE, gen(seed))
    l, _, vt = torch.linalg.svd(U.T @ W)
    aligned = U @ (l @ vt)
    return dict(true=W, permuted=U, aligned=aligned), dict(
        gram=relative(U @ U.T, W @ W.T),
        gap=relative(U, W),
        aligned=relative(aligned, W),
        retained=[a.retained, b.retained],
    )


@torch.no_grad()
def run(op, check, name, key, x, y, e, z, masks):
    Y = one_hot(y).double()
    target = Y - Y.mean(0)
    s, m = torch.std_mean(x.double(), (0, 1), correction=0)
    X = (x.double() - m) / s.clamp_min(1e-3)
    E = (e.double() - m) / s.clamp_min(1e-3)
    out = dict(
        source=key,
        shape=list(x.shape),
        samples={k: int(t.sum()) for k, t in masks.items()},
        rows=[],
    )
    for seed in SEEDS:
        weights, metrics = axes(X, target, 24, seed)
        row = dict(seed=seed, metrics=metrics, variants={})
        for arm, W in weights.items():
            h = X @ (0.2 * W)
            v = E @ (0.2 * W)
            a = linear(h, v, Y)
            if arm == "true":
                affine = a
            g, p = op(h), op(v)
            err = float((p[:8] - check(v[:8]).message).abs().max())
            assert err < 1e-9, err
            if arm == "true":
                truth = p
            row["variants"][arm] = dict(
                native=err,
                affine_gap=relative(a, affine),
                message_gap=relative(p, truth),
                linear=score(a, z, masks),
                flow=readout(g, p, Y, z, masks),
            )
        print(
            name,
            seed,
            metrics,
            {k: t["flow"]["count"] for k, t in row["variants"].items()},
            file=sys.stderr,
            flush=True,
        )
        out["rows"].append(row)
    return out


def review(data):
    base = json.loads(Path(__file__).with_name("flow_write.json").read_text())
    assert data.keys() == base.keys()
    for name, panel in data.items():
        for k in ["source", "shape", "samples"]:
            assert panel[k] == base[name][k]
        rows = panel["rows"]
        assert [r["seed"] for r in rows] == list(SEEDS)
        narrow = panel["shape"][-1] > 24
        for row in rows:
            t = row["metrics"]
            v = row["variants"]
            assert set(v) == {"true", "permuted", "aligned"}
            assert 0 <= t["aligned"] <= t["gap"] + 1e-12
            assert all(0 <= a <= 1 + 1e-10 for a in t["retained"])
            for q in v.values():
                assert q["native"] < 1e-9
                for mode in ("linear", "flow"):
                    u = q[mode]
                    assert (
                        len(bytes.fromhex(u["pred"])) == 32
                        and u["count"].keys() == panel["samples"].keys()
                    )
                    assert all(0 <= a <= panel["samples"][k] for k, a in u["count"].items())
            assert v["permuted"]["linear"] == v["aligned"]["linear"]
            if narrow:
                assert min(t["gram"], t["aligned"]) > 1e-5
            else:
                assert (
                    max(
                        t["gram"],
                        t["aligned"],
                        v["permuted"]["affine_gap"],
                        v["aligned"]["message_gap"],
                    )
                    < 1e-9
                )
                assert v["true"]["linear"] == v["permuted"]["linear"]
                assert v["true"]["flow"] == v["aligned"]["flow"]
        print(
            name,
            "gram,aligned,logit,flow",
            *[max(r["metrics"][k] for r in rows) for k in ("gram", "aligned")],
            max(r["variants"]["permuted"]["affine_gap"] for r in rows),
            max(r["variants"]["aligned"]["message_gap"] for r in rows)
        )
        for g, n in panel["samples"].items():
            for f in ("linear", "flow"):
                print(
                    name,
                    g,
                    f,
                    {
                        k: round(100 * mean(r["variants"][k][f]["count"][g] for r in rows) / n, 3)
                        for k in rows[0]["variants"]
                    },
                )


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if sys.argv[1:] == ["--review"]:
        review(json.loads(Path(__file__).with_name("orientation.json").read_text()))
        return
    if sys.argv[1:]:
        raise SystemExit("Expected no argument or --review")
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder) / "orientation_native.py"
        p.write_text(build_smooth())
        sys.path.insert(0, folder)
        try:
            import orientation_native

            op = orientation_native.FastNet(quadratic=True).double().transport
            ref = BoundaryFlow(dtype=torch.double)
            result = {args[0]: run(op, ref, *args) for args in panels()}
        finally:
            sys.path.pop(0)
    print(json.dumps(result, indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
