"""Recount identical top-one interventions, stratified by frozen routing and position."""

from pathlib import Path
import json, sys
import numpy as np
from projection_record import packed
from soft_record import read_all


def run(folder):
    d, h, times = packed("proj", folder)
    old, meta, _ = read_all(Path("."))
    x = d["data"]
    spec = h["fixed"]
    assert x.shape == (192, 16, 4, 6) and spec["arms"] == [
        "projection",
        "single",
        "first",
        "full",
    ]
    assert spec["metrics"] == ["kl", "max_abs", "tv", "margin", "p_target_new", "gain"]
    assert (
        d["kkt"].max() < 1e-10
        and (x[..., 3] >= 0.25).all()
        and (d["fp32"][..., 1] >= 0.25).all()
    )
    assert (x[..., 0] >= -1e-12).all() and (x[..., 0] >= x[:, :, :1, 0] - 1e-10).all()
    assert np.allclose(x[:, :, 0, 3], np.maximum(0.251, d["orig"]), atol=1e-10, rtol=0)
    assert np.allclose(x[:, :, 0, 2], x[:, :, 0, 5], atol=1e-10, rtol=0)
    assert np.allclose(x[:, :, 1, 2], x[:, :, 1, 5], atol=1e-10, rtol=0)
    assert ((d["active"] == 0) == (d["orig"] >= 0.251)).all()
    assert (d["active"] <= d["n"][:, None]).all()
    mask = old["rate"][:, :, 0].astype(bool)
    for j, k in [(1, 2), (2, 1), (3, 0)]:
        assert np.allclose(
            old["kl"][:, k, :, 0],
            np.where(mask, x[:, None, :, j, 0], 0),
            atol=2e-5,
            rtol=5e-5,
        )
        assert np.allclose(
            old["gap"][:, k, :, 0],
            np.where(mask, x[:, None, :, j, 3], d["orig"][:, None]),
            atol=4e-5,
            rtol=1e-5,
        )

    def pack(a):
        return np.round(a, 10).tolist()

    def stat(m, s):
        b = x[s][m]
        if len(b) == 0:
            return dict(n=0)
        return dict(
            n=len(b),
            mean_kl=pack(b[:, :, 0].mean(0)),
            max_kl=pack(b[:, :, 0].max(0)),
            max_abs=pack(b[:, :, 1].max(0)),
            mean_tv=pack(b[:, :, 2].mean(0)),
            margin_min=pack(b[:, :, 3].min(0)),
            projection_over_single=round(
                float(b[:, 0, 0].sum() / max(1e-20, b[:, 1, 0].sum())), 9
            ),
            strict_kl=int((b[:, 0, 0] < b[:, 1, 0] - 1e-10).sum()),
        )

    ranges = {
        "all": slice(None),
        "good": slice(0, 3),
        "neighbors": slice(3, 13),
        "same": slice(13, 16),
    }
    res = {}
    for k, sl in [("all", slice(None)), ("dev", slice(64)), ("test", slice(64, None))]:
        res[k] = {}
        for key, t in ranges.items():
            m = np.zeros_like(d["active"][sl], dtype=bool)
            m[:, t] = True
            res[k][key] = stat(m, sl)
    models = {}
    for j, name in enumerate(meta["models"]):
        s = slice(64, None)
        models[name] = {}
        for key, t in ranges.items():
            m = np.zeros_like(mask[s, j])
            m[:, t] = mask[s, j, t]
            models[name][key] = stat(m, s)
    return dict(
        arms=spec["arms"],
        independent=spec["test"],
        clock=times,
        max_residual=d["kkt"].max(0).tolist(),
        max_fp32_kl_change=float(abs(d["fp32"][:, :, 0] - x[:, :, 0, 0]).max()),
        min_fp32_margin=float(d["fp32"][:, :, 1].min()),
        unchanged=int((d["active"] == 0).sum()),
        active_quantiles=np.quantile(d["active"], [0, 0.5, 0.95, 1]).tolist(),
        max_candidate_columns=int(d["n"].max()),
        counts=res,
        active_test=models,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
