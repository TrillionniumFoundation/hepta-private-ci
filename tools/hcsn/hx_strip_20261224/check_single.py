"""Evaluate stored pointwise scores without loading raw media or fitting an encoder."""

from pathlib import Path
import json
import numpy as np
from check_match import duplicate
from check_views import load

SCORES = (
    "original dot cosine candidate temporal temporal_cos shared shared_cos full full_cos".split()
)


def verify():
    keep = duplicate()
    for task in ("A", "V"):
        data = json.loads(Path(f"single_{task}.json").read_bytes())
        panel, groups = load(task, "script")
        out = 32 if task == "A" else 36
        for row, ref in zip(data, panel["rows"], strict=True):
            assert all(row[k] == ref[k] for k in ("method", "seed", "predictions"))
            assert row["extraction"] > 0 and row["affine_error"] < 1e-8
            h = row["width"]
            assert h == (
                68 - out
                if row["method"] in ("frame", "position")
                else 12 if row["method"] == "wide12" else 24
            )
            for k, n in (("shared", 1), ("full", 8)):
                r = row["stats"][k]
                assert r["weights"] == (h * n + 1) * (out * n + 1)
                assert r["residual"] < 1e-9 and r["seconds"] > 0
            for z, r in zip(row["scores"], ref["scores"], strict=True):
                assert set(z) == set(SCORES)
                a = np.asarray(list(z.values()))
                assert a.shape == (10, 27) and a.min() >= 0 and a.max() <= 1
                np.testing.assert_allclose(z["original"], np.array(r)[1, :, 2], rtol=0, atol=1e-12)

        def get(k, sc):
            t = np.mean([[s[sc] for s in r["scores"]] for r in data if r["method"] == k], axis=0)
            return t

        print(task, "known, novel, novel without duplicate, IEO")
        for k in groups:
            for sc in SCORES:
                a, b, c = get(k, sc)
                print(
                    k,
                    sc,
                    np.round(100 * np.array([a.mean(), b.mean(), b[keep].mean(), c.mean()]), 3),
                )
        for sc in ("full", "full_cos", "shared", "shared_cos"):
            assert np.array_equal(get("frame", sc), get("position", sc))
        # Paired resampling at actor level across seeds, not across training replicas.
        ids = np.random.default_rng(441).integers(0, 27, (20000, 27))
        for k in ("wide12", "frame", "write", "lif"):
            diff = get("hcsn", "shared_cos") - get(k, "shared_cos")
            intervals = np.quantile(diff[:, ids].mean(-1), [0.025, 0.975], axis=1)
            print("HCSN less", k, "points", np.round(intervals * 100, 3).T.tolist())
    print("64 trained or fitted models checked")


if __name__ == "__main__":
    verify()
