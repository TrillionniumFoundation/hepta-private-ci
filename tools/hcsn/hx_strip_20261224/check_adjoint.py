"""Check the exact bundled code, GPU artifact, BP fingerprints, timing and kernel storage."""

from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean, median

from adjoint_suite import source
from check_cuda import read


def check():
    cpu, gpu, _ = read()
    assert (
        sha256(source().encode()).hexdigest()
        == "121e191cd4716395fcd17c24904972c62f2be55c10b52f524c33d761fd291c1c"
    )
    compare = json.loads(Path("adjoint_reference.json").read_text())
    for device, base in [("cpu", cpu), ("cuda", gpu)]:
        r = json.loads(Path(f"fast_{device}.json").read_text())
        if device == "cuda":
            assert (
                sha256(json.dumps(r).encode()).hexdigest()
                == "cace7134c34fc2d7c5bac03f81bbff98e0ae9d4eabf4d62f9d4a6039b7e057c3"
            )
        else:
            assert compare["torch.float32"] == r["checks"]
            assert max(p[1] for p in compare["torch.float64"].values()) < 1e-8
        for k in [
            "dataset",
            "train",
            "eval",
            "epochs",
            "steps",
            "torch",
            "accelerator",
            "numpy",
            "scipy",
            "sklearn",
        ]:
            assert r[k] == base[k]
        assert max(p[1] for p in r["checks"].values()) < 0.003
        arms = ["white_dual", "fast", "fast_ridge", "fast_kernel", "raw_kernel", "lif", "attention"]
        plan = []
        for seed in [11, 37, 83, 127, 211]:
            modes = arms.copy()
            random.Random(seed).shuffle(modes)
            plan.extend((seed, m) for m in modes)
        assert [(u["seed"], u["mode"]) for u in r["results"]] == plan
        old = {(v["seed"], v["mode"]): v for v in base["results"]}
        for v in r["results"]:
            m = v["mode"]
            assert v["device"] == device and v["query"] > 0 and v["train"] > 0
            if m.endswith("_kernel"):
                assert v["grad"] is None and v["coefficients"] == 13470
                assert v["center_bytes"] == 1347 * 8 * (64 if m == "raw_kernel" else 192)
            else:
                prev = old[v["seed"], m.replace("fast", "white_dual")]
                assert (v["correct"], v["pred"]) == (prev["correct"], prev["pred"])
                if m == "fast_ridge":
                    assert v["grad"] is None
                else:
                    assert 0 < v["grad"] < 1e10
        for m in arms:
            runs = [v for v in r["results"] if v["mode"] == m]
            print(
                device,
                m,
                round(mean(x["correct"] for x in runs) / 4.5, 3),
                median(x["train"] for x in runs),
                median(x["query"] for x in runs),
                round(max(x["peak"] or 0 for x in runs) / 2**20, 3),
            )


if __name__ == "__main__":
    check()
