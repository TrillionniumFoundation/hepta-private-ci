"""Recompute costs, coverage and agreement from three linked families of transfer records."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median

DIGEST = {
    "boundary_teachers.py": "54a7690a1a60005701b90cfd0ff12a82307c56487e23928aa34c0e7b3f43f879",
    "all_layers.py": "487c727ebfeae85b4ed6c503abeeba97abba1f1fa2579ecba5d71e0062aa8452",
    "all_layers_bench.py": "f4f39aa3d00c29d20cbf109208949ffd9a0d24c51677850a952a7fcfb9daae69",
    "minimal_layers.py": "b631bd1c35c5f35f5e43a7bcf427cd21fd53af7f334017663bd9cb0b681b2af9",
    "minimal_bench.py": "ade5c558ae18cbe4fca3bf24bf057dde1a45231104dea76c2eaaa739a7a8a72f",
    "scalar_transport.py": "e0ff9fef96134ac1f16f4106b21e1aed698e3ffd640d9bf26aeeef2740de29a0",
    "scalar_bench.py": "f7f8fd5f6f154d4afebd0d8924b62ec3e50d51c17408de59da5ba12a6fd2b67c",
    "all_layers.json": "9b220ca7b3bd79c20cfdda7f51db9ea0723d53f931f091f53765f9e0da498df7",
    "minimal.json": "31595c5f084e88355fc9cca88e46b09ec4b53f3f511aa14604b57bf3d2bc754f",
    "scalar.json": "5833f032e32a0c3b64c65cbefc275bebc41a982d23d60643d29264f9cfb2daf6",
}


def check():
    for p, h in DIGEST.items():
        assert sha256(Path(p).read_bytes()).hexdigest() == h, p
    a, b, c = [
        json.loads(Path(p + ".json").read_text()) for p in ["all_layers", "minimal", "scalar"]
    ]
    assert a["probe"] == b["probe"] == c["probe"]
    seed = (11, 37, 83, 127, 211)
    sources = {x["seed"]: x for x in a["source"]["results"]}
    assert tuple(sources) == seed and all(x["n"] == 2842 for x in sources.values())
    cost = {"torch.float64": 8, "torch.float32": 4, "torch.float16": 2}
    for d in [a, b, c]:
        for r in d["results"]:
            if "error" in r:
                assert r["error"] == "unreachable first boundary"
                continue
            src = sources[r["seed"]]
            assert 0 <= r["correct"] <= 450
            assert abs(src["correct"] - r["correct"]) <= r["flips"] <= 450
            assert (r["prediction"] == src["prediction"]) == (r["flips"] == 0)
            if "stats" in r:
                assert [s["columns"] for s in r["stats"]] == [9, 25, 193]
                assert min(s["condition"] for s in r["stats"]) >= 1

    def summarize(label, rows):
        ok = [r for r in rows if "error" not in r]
        print(
            label,
            len(ok),
            "complete, flips and correct",
            sum(r["flips"] for r in ok),
            sum(r["correct"] for r in ok),
            "max scores",
            max(r["max_score"] for r in ok),
        )
        if "stats" in ok[0]:
            print("conditions", *[max(r["stats"][i]["condition"] for r in ok) for i in range(3)])
        if "write" in ok[0]:
            print("median solve", median(r["write"] for r in ok))

    assert len(a["results"]) == 10 and len(b["results"]) == 45 and len(c["results"]) == 95
    for wire, n in cost.items():
        if n >= 4:
            rows = [q for q in a["results"] if q["wire"] == wire]
            assert [q["seed"] for q in rows] == list(seed)
            assert all(q["bytes"] == n * (96 + 256 * 58) and not q["flips"] for q in rows)
            summarize("overdetermined " + wire, rows)
        for mode in ("qr", "fixed", "parameters"):
            rows = [q for q in b["results"] if q["wire"] == wire and q["method"] == mode]
            assert [q["seed"] for q in rows] == list(seed)
            assert all(q["sizes"] == [2842 * n, 227 if mode == "qr" else 0] for q in rows)
            summarize(mode + " " + wire, rows)
    for tag in ["".join(bits) for bits in product("01", repeat=4)] + [
        "raw16",
        "inverse_half",
        "inverse16",
    ]:
        rows = [q for q in c["results"] if q["method"] == tag]
        assert [q["seed"] for q in rows] == list(seed)
        size = 5911 + (0 if tag == "inverse_half" else 16)
        if tag.isdecimal():
            size = 227 + sum(
                (4 - 2 * int(v)) * n for v, n in zip(tag, [96, 216, 600, 1930], strict=True)
            )
        assert all(q["bytes"] == size for q in rows)
        assert all(q.get("where", "layer2") == "layer2" for q in rows)
        if tag in ("0000", "1111"):
            wire = "torch.float32" if tag == "0000" else "torch.float16"
            prev = [q for q in b["results"] if q["wire"] == wire and q["method"] == "qr"]
            for x, y in zip(prev, rows, strict=True):
                for k in ("prediction", "error", "flips", "correct"):
                    assert x.get(k) == y.get(k)
        if tag == "inverse16":
            assert all(q["flips"] == 0 for q in rows)
        summarize(tag, rows)


if __name__ == "__main__":
    check()
