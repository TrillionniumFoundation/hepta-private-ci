"""Compare computation bundles, normal equation residuals and paired T4 predictions."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import median, mean

from center_kernel import build_centered
from kernel_factor import build_factor
from patch_trial import PATCH_ARMS


def check():
    base = json.loads(Path("patch_t4.json").read_text())
    for key, factory, code, artifact in [
        (
            "centered",
            build_centered,
            "b915136a9fa489384586afc0e246aba32d2f8cdd4f6f253ff436f8bdb1f6529f",
            "a6c3411fb6dc1452ce2b97731417bba9ccb9982f61460cc10a62e1fb521e53ec",
        ),
        (
            "penalty",
            build_factor,
            "689aab5b5ff598b3ccdde4344133fb3292b510910b6af4b06952f600bdb198cc",
            "fb36eb283f47f36ff442315404db9e343a282d0da0babb0e4cc8e41d486b4a8c",
        ),
    ]:
        r = json.loads(Path(key + "_t4.json").read_text())
        assert sha256(factory().encode()).hexdigest() == code
        assert (
            sha256(json.dumps(r, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
            == artifact
        )
        assert all(r[k] == base[k] for k in ("hardware", "key", "torch", "cuda"))
        for x, y in zip(base["results"], r["results"], strict=True):
            assert all(x[p] == y[p] for p in ("mode", "seed", "centers", "coeff", "dim"))
            assert 0 < y["feature"] <= y["fit"] and min(y["peak"], y["query"]) > 0
            assert 0 <= y["fp64_residual"] < 2e-7
        print(
            key,
            "setup",
            r["setup"],
            "same prediction/validation count",
            *[
                sum(x[prop] == y[prop] for x, y in zip(base["results"], r["results"], strict=True))
                for prop in ("pred", "val")
            ]
        )
        for m in PATCH_ARMS:
            v = [q for q in r["results"] if q["mode"] == m]
            print(
                m,
                sum(bool(q["fallback"]) for q in v),
                mean(q["correct"] / 100 for q in v),
                *[median(q[s] for q in v) for s in ("feature", "fit", "query")],
                round(max(q["peak"] for q in v) / 2**20, 2),
                max(q["fp64_residual"] for q in v),
                [len(q["refinement"]) for q in v]
            )


if __name__ == "__main__":
    check()
