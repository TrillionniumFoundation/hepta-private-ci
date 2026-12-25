"""Rebuild paired summaries from all frozen observations and reject missing outcomes."""

from pathlib import Path
import hashlib, json, math
import numpy as np
import torch
from byte_net import METHODS, SEEDS, PREFIX
from maturity import STUDY, HELD
from byte_host import SUFFIX

CPU = [461, 577, 619]
NPARAMS = {"lif": 25576, "gru": 25408, "attention": 25152}
PAIRS = [
    ("split", "flat"),
    ("history", "split"),
    ("maturity", "history"),
    ("cross", "split"),
    ("hybrid", "cross"),
    ("cross", "sigcross"),
    ("hybrid", "pair"),
    ("hybrid", "lif"),
    ("hybrid", "gru"),
    ("hybrid", "attention"),
]


def read(path):
    return json.loads(Path(path).read_text())


def verify(panel, n=32768):
    assert panel["n"] == n and 0 <= panel["correct"] <= n
    assert len(panel["blocks"]) == n // 512
    assert 0 < min(panel["blocks"]) <= max(panel["blocks"]) < 100
    assert abs(np.mean(panel["blocks"]) - panel["bpb"]) < 1e-9
    return panel["bpb"]


def mean(values):
    return float(np.mean(list(values)))


def compare(a, b):
    d = np.array(a) - np.array(b)
    assert d.ndim == 2 and len(d) == 3
    g = d.mean(1)
    l = d.mean(0)
    return dict(
        change=mean(g),
        seeds=g.tolist(),
        better=int((g < 0).sum()),
        blocks_better=int((l < 0).sum()),
        blocks=len(l),
        worst_block=float(l.max()),
    )


def panel(path, old=None):
    second = path.startswith("maturity")
    methods = STUDY if second else METHODS
    host = "cuda" not in path
    seeds = CPU if host else SEEDS
    run = read(path)
    assert run["text"] == PREFIX
    assert run["load"] > 0 and run["warmup"] > 0
    if host:
        assert run["gpu"] is None and run["device"] == "cpu"
    else:
        assert "T4" in run["gpu"] and run["device"] == "cuda"
        receipt = read("age_rog.json" if second else "byte_rog.json")
        assert (
            receipt["states"] == ["PLANNED", "REMOTE_TERMINAL", "COLLECTED"]
            and receipt["release"] == "released"
        )
        assert (
            receipt["outcome"]["compute_succeeded"]
            and receipt["spec"]["accelerator"] == "T4"
        )
        assert (
            hashlib.sha256(Path(path).read_bytes()).hexdigest()
            == receipt["files"][0]["sha256"]
        )
    extra = "confirmation" if second else ("suffix" if host else None)
    if second:
        assert run["confirmation_text"] == HELD
        assert run["cuda_reduction"] == sum(i**2 for i in range(117))
        assert run["check_device"].startswith("cpu" if host else "cuda")
    recorded = run["records"]
    M = {(z["seed"], z["method"]): z for z in recorded}
    assert len(recorded) == len(M) == len(seeds) * len(methods)
    repeat = []
    if old:
        refs = {(r["seed"], r["method"]): r for r in read(old)["records"]}
    for seed in seeds:
        rng = torch.Generator().manual_seed(seed + 3900)
        indices = torch.randint(262145 - 64, (300, 16), generator=rng)
        digest = hashlib.sha256(indices.numpy().tobytes()).hexdigest()
        for name in methods:
            r = M[seed, name]
            assert r["steps"] == 300 and r["index_digest"] == digest
            assert r["parameters"] == NPARAMS.get(name, 25568)
            assert all(
                r[k][0] <= 1e-5 and r[k][1] > 1e-7
                for k in ["causal_before", "causal_after"]
            )
            assert [t[0] for t in r["history"]] == list(range(50, 301, 50))
            assert r["wall"] >= r["history"][-1][2] > 0 and r["process"] > 0
            assert np.all(np.diff([p[2] for p in r["history"]]) > 0)
            chosen = min(r["history"], key=lambda t: t[1])
            assert chosen[:2] == [r["best"], r["validation"]]
            test = r["test"]
            verify(test)
            if extra:
                verify(test[extra], 131072 if second else 262144)
            if old and (seed, name) in refs:
                oldrow = refs[seed, name]
                assert (
                    oldrow["index_digest"] == digest
                    and oldrow["parameters"] == r["parameters"]
                )
                repeat.append(
                    dict(
                        seed=seed,
                        name=name,
                        validation=max(
                            abs(i[1] - j[1])
                            for i, j in zip(
                                r["history"], oldrow["history"], strict=True
                            )
                        ),
                        test_blocks=float(
                            np.max(
                                abs(np.array(test["blocks"]) - oldrow["test"]["blocks"])
                            )
                        ),
                    )
                )
    out = dict(
        framework=run["torch"],
        device=run["device"],
        gpu=run["gpu"],
        load=run["load"],
        warmup=run["warmup"],
        extra=extra,
        seeds=seeds,
        methods={},
    )
    if second:
        out["replay"] = repeat
    for name in methods:
        items = [M[s, name] for s in seeds]
        v = dict(
            parameters=items[0]["parameters"],
            validation=mean(t["validation"] for t in items),
            test=mean(t["test"]["bpb"] for t in items),
            accuracy=mean(t["test"]["correct"] / t["test"]["n"] for t in items),
            wall=mean(t["wall"] for t in items),
            cpu=mean(t["process"] for t in items),
            peak=None if host else max(t["peak_bytes"] for t in items),
        )
        for limit in [4.0, 3.5]:
            stops = [
                next(((i, t) for i, x, t in r["history"] if x <= limit), None)
                for r in items
            ]
            v[str(limit)] = dict(hit=sum(z is not None for z in stops), first=stops)
        if extra:
            v[extra] = mean(t["test"][extra]["bpb"] for t in items)
            v["delta"] = v[extra] - v["test"]
            v["extra_accuracy"] = mean(
                t["test"][extra]["correct"] / t["test"][extra]["n"] for t in items
            )
        out["methods"][name] = v
    comparisons = PAIRS if second else [("pair", k) for k in methods if k != "pair"]
    for key in ["test"] + ([extra] if extra else []):

        def values(name):
            rows = [M[s, name]["test"] for s in seeds]
            return [(r if key == "test" else r[key])["blocks"] for r in rows]

        out[key + "_pairs"] = {
            a + "-" + b: compare(values(a), values(b)) for a, b in comparisons
        }
    return out


def direct():
    d = read("byte_direct.json")
    assert d["network"]["parameters"] == 25568
    assert d["network"]["projection_error"] < 2e-5 and d["test_checks"] == 1280
    costs = (
        np.array(d["count"])
        + d["network"]["install"]
        + np.array(d["network"]["moments"])
    )
    out = dict(head={}, count={})
    for k in ("1", "4"):
        r = d["network"][k]
        assert min(r["grid"], key=lambda x: x[1])[:2] == r["validation"]
        assert r["causal"][0] < 1e-5 and r["causal"][1] > 1e-7
        out["head"][k] = dict(
            test=verify(r["test"]),
            suffix=verify(r["test"]["suffix"], 262144),
            lam=r["validation"][0],
            validation=r["validation"][1],
            whole_shared_plus_own=(costs + np.array(r["selection"])).tolist(),
        )
    for k in ("0", "1", "2", "4"):
        out["count"][k] = dict(
            test=verify(d["test"][k]),
            suffix=verify(d["suffix"][k], 262144),
            validation=verify(d["validation"][k]),
            bytes=d["bytes"][int(k)],
        )
    s = read("sparse_panel.json")
    out["sparse"] = {}
    for name, m in s["models"].items():
        a = dict(
            rows=m["rows"],
            weights=m["weights"],
            quantized=m["quantized"],
            compact_bytes=m["packed"],
            fit=(
                np.array(s["fit"]["count"]) + s["fit"]["write"] + np.array(m["build"])
            ).tolist(),
        )
        for split, n in [
            ("test", 32768),
            ("validation", 32768),
            ("suffix", 262144),
            ("confirmation", 131072),
        ]:
            a[split] = verify(m[split], n)
            if name in ["exact1", "exact2", "exact4"] and split != "confirmation":
                assert abs(a[split] - out["count"][name[-1]][split]) < 1e-10
            if "unpacked_bpb" in m[split]:
                assert abs(a[split] - m[split]["unpacked_bpb"]) < 4 * (
                    0.031251
                ) * 2 / math.log(2)
        out["sparse"][name] = a
    q = read("sparse_boundary.json")
    assert q["relative"] < 2e-5 and q["saturated"] == 0 and q["backward"] > 0
    assert max(r["max_log_error"] for r in q["cases"]) < 1.0e-7
    assert out["sparse"]["yield100352"]["compact_bytes"] + s["curve_bytes"] <= 102272
    out["suffix_digest"] = SUFFIX
    return out


def run():
    d = dict(t4=panel("byte_cuda.json"), host=panel("byte_cpu.json"), direct=direct())
    Path("byte_results.json").write_text(
        json.dumps(d, indent=1, allow_nan=False) + "\n"
    )
    for fn, primary, name in [
        ("maturity_host.json", "byte_cpu.json", "maturity_host_results.json"),
        ("maturity_cuda.json", "byte_cuda.json", "maturity_cuda_results.json"),
    ]:
        if Path(fn).is_file():
            a = panel(fn, primary)
            Path(name).write_text(json.dumps(a, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    run()
