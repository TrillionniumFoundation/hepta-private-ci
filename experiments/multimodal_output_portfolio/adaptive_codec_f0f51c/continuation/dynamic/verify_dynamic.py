"""Recompute exact planning certificates from published moments, then audit evaluation totals."""

import json
import math
import sys
from fractions import Fraction
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = HERE.parents[1]
F = HERE / "frontier"
N = HERE / "native"
U = HERE.parent / "memory" / "hybrid"
Z = HERE / "barrier"
sys.path[:0] = list(map(str, (HERE, F, Z, W / "recourse")))

import enter
import freeze

import empirical as e
import liquidity
import reservation as pr
import reserve_policy as rp


def read(path):
    return json.loads(path.read_text())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def bindings(index, files):
    require(index == {v.name: e.digest(v) for v in files}, "digest mismatch")


def same(path, actual):
    require(read(path) == json.loads(json.dumps(actual, allow_nan=False)), path.name)


def near(a, b):
    require(abs(a - b) < 1e-13, (a, b))


def plan():
    if not __debug__:
        raise RuntimeError("enable assertions")
    lock = rp.verify_lock(deep=True)
    require(len(lock["records"]) == 288, "reservation count")
    same(HERE / "liquidity_v1.json", liquidity.check())
    same(freeze.LOCK, freeze.generate())
    same(Z / "entry_v1.json", enter.run())
    print(
        "recomputed 288 reservation certificates, 12 liquidity cases, 72 frontiers and 12 entry envelopes",
        flush=True,
    )


def averages(panel, cap):
    for name, target in panel["average"].items():
        rows = [panel["individual"][f"{s}{name}"] for s in e.SEEDS]
        for k, v in target.items():
            near(v, sum(x[k] for x in rows) / 3)
        for r in rows:
            require(all(math.isfinite(x) for x in r.values()), "finite")
            limit = cap if cap else int(name[-2:])
            require(
                r["sent"] <= r["reserved"] + 1e-10 and r["reserved"] <= limit + 1e-10,
                "capacity",
            )
            near(r["failed"], r["attempts"] / 8)
            near(r["attempts"], r["received"] + r["failed"])
    for item in panel["comparisons"].values():
        u, v = item["difference"]

        def select(k):
            return k if cap else ("joint65" if k == "early" else k + "99")

        near(
            item["gain"],
            panel["average"][select(u)]["J"] - panel["average"][select(v)]["J"],
        )
        for seed, d in zip(e.SEEDS, item["seeds"], strict=True):
            near(
                d,
                panel["individual"][str(seed) + select(u)]["J"]
                - panel["individual"][str(seed) + select(v)]["J"],
            )


def hazard(frozen, previous):
    for d in pr.PRICES:
        cols = []
        curves = list(frozen["individual"].items()) + [("mean", frozen["overall"])]
        for key, spec in curves:
            h = spec["hazards"][str(d)]
            a = [Fraction(v) for v in h["coefficients"]]
            require(h["degree"] == len(a) - 1 <= 8, "degree")
            if key != "mean":
                cols.append(a)
            else:
                require(
                    a
                    == [sum(r) / 3 for r in zip_longest(*cols, fillvalue=Fraction(0))],
                    "seed pool",
                )

            def value(x, a=a):
                return sum(c * x**i for i, c in enumerate(a))

            for p, y in zip((0, 1, 2, 4, 6, 8), h["grid"], strict=True):
                near(float(value(Fraction(p, 8))), y)
            if d in (128, 1024):
                metric = "J" if d == 1024 else "J_original"
                items = previous["average"] if key == "mean" else previous["individual"]
                tag = "" if key == "mean" else key
                near(
                    h["grid"][1],
                    items[tag + "joint99"][metric] - items[tag + "joint65"][metric],
                )


def audit():
    live = read(F / "live_value_v1.json")
    frozen = read(Z / "frozen_v1.json")
    require(
        live["program"] == e.digest(F / "score_capacity.py")
        and live["ledger"] == e.digest(HERE / "scoring.py")
        and live["policy"] == e.digest(freeze.LOCK),
        "frontier evaluation",
    )
    require(
        frozen["program"] == e.digest(Z / "frozen_policy.py")
        and frozen["reference"] == e.digest(F / "live_value_v1.json")
        and frozen["plan"] == e.digest(Z / "PLAN_ZH.md"),
        "price response",
    )
    native = read(N / "dispatch_v1.json")
    require(
        native["source"] == e.digest(N / "dispatcher.py")
        and native["artifact"]["source"] == e.digest(N / "dispatch.hia")
        and native["main"] == e.digest(rp.LOCK)
        and native["frontier"] == e.digest(freeze.LOCK),
        "dispatch",
    )
    require(
        read(N / "reference_v1.json")["source"] == e.digest(N / "prepare_reference.py"),
        "template preparation",
    )
    jobs = paths = media = volume = 0
    for key, n in (("train", 988), ("ieo", 584), ("rav", 2880)):
        source = HERE / (
            "training_v1.json" if key == "train" else "materials_" + key + "_v1.json"
        )
        material = read(source)
        bindings(
            material["versions"],
            [
                HERE / "PLAN_ZH.md",
                HERE / "material_dynamic.py",
                HERE / "causal_wire.py",
                HERE.parent / "policies_v1.json",
                U / "mux_v1.json",
                U.parent / "rate/allocation_v1.json",
            ],
        )
        require(
            material["stage"] == key
            and material["requests"] == n
            and material["histories"] == n * 180
            and len(material["models"]) == 36,
            "material",
        )
        if key == "train":
            continue
        item = read(HERE / f"scored_{key}_v1.json")
        upper = live["results"][key]
        require(
            item["implementation"] == live["ledger"]
            and item["materials"] == upper["materials"] == e.digest(source)
            and item["lock"] == e.digest(rp.LOCK),
            "scoring",
        )
        for d in map(str, pr.PRICES):
            averages(item["rates"][d], 51)
            averages(upper["panels"][d], None)
        hazard(frozen["result"][key], upper["panels"]["1024"])
        wire = read(N / f"wire_{key}_v1.json")
        bindings(
            wire["inputs"],
            [
                N / "sender.py",
                N / "receiver.py",
                N / "dispatch_v1.json",
                N / "reference_v1.json",
                F / "live_value_v1.json",
                U / "native/deliveries_v1.json",
                U / "native/native_v1.json",
            ],
        )
        for s in e.SEEDS:
            for arm in ("joint", "naive"):
                x = wire["policies"][f"{s}-1024-{arm}-99"]
                require(
                    x["requests"] == n and x["paths"] == sum(x["histories"].values()),
                    "wire counts",
                )
                for k, v in upper["panels"]["1024"]["individual"][
                    str(s) + arm + "99"
                ].items():
                    near(x["metrics"][k], v)
                jobs += n
                paths += x["paths"]
                media += sum(x["sizes"])
                volume += x["wire_bytes"]
    print("evaluation totals", jobs, paths, 4 * paths, media, volume)


if __name__ == "__main__":
    plan()
    audit()
