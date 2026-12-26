"""Compare smooth gates on exactly the same relation gap and full physical directions."""

from pathlib import Path
import sys, json
import numpy as np
from projection_record import packed
from soft_record import read_all
from soft_summary import score
from relation_results import read


def run(folder):
    d, h, t = packed("matched", folder)
    origin, m, _ = read_all(Path("."))
    top, gap, kl = (d[k] for k in ("top", "gap", "kl"))
    y = read("relation_ids.json")
    target = np.array([row[2] for row in y["dev"] + y["test"]])
    old = origin["original"]
    assert h["fixed"]["models"] == m["models"]
    assert top.shape == (192, 42, 6, 16) and (kl >= -1e-9).all()
    assert np.array_equal(top == target[:, None, None, None], gap > 0)
    assert np.array_equal(top[:, :, :2], origin["top"][:, 0][:, :, [0, 3]])
    assert np.allclose(
        kl[:, :, :2], origin["kl"][:, 0][:, :, [0, 3]], atol=2e-5, rtol=1e-5
    )
    arms = h["fixed"]["arms"]
    assert arms == ["binary", "option", "sigmoid2", "cubic", "algebraic", "matched"]
    out = {}
    for j, label in enumerate(m["models"]):
        mode, seed, model = label.split("_")
        q = out.setdefault(mode, {}).setdefault(model, {})
        for sl, k in [(slice(64), "dev"), (slice(64, None), "test")]:

            def calc(i):
                return score(
                    top[sl, j, i], gap[sl, j, i], kl[sl, j, i], old[sl], target[sl]
                )

            ref = calc(1)[1]
            for i, key in enumerate(arms):
                r, ok = calc(i)
                assert r[0] == len(ok)
                item = [
                    *r,
                    int((ref & ~ok).sum()),
                    int((ok & ~ref).sum()),
                    int((top[sl, j, 1] != top[sl, j, i]).sum()),
                ]
                q.setdefault(key, {}).setdefault(k, []).append(item)
    for mode, block in out.items():
        for name, rec in block.items():
            for key, d0 in rec.items():
                for k in ["test", "dev"]:
                    a = d0[k]
                    assert len(a) == 3
                    d0[k] = [np.round(np.mean(a, 0), 8).tolist(), [r[4] for r in a]]
    return dict(
        replay=int(d["n"].sum()),
        total=int(top.size),
        clock=t,
        gate=h["gate_cost"],
        calibration=h["fixed"]["curve"],
        labels=[
            "main",
            "para",
            "near",
            "same",
            "strict",
            "kl_same",
            "kl_near",
            "margin_para",
            "only_option",
            "only_control",
            "different_positions",
        ],
        results=out,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
