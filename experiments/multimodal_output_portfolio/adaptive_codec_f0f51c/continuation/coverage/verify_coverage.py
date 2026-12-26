"""Public cross-checks of continuation records. No media, weights or NumPy required."""

import hashlib
import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent
SEEDS = (17, 71, 131)
STOP = [0, False, []]
V = [2, False, [[24, False, []]]]


def read(stem):
    return json.loads((BASE / (stem + "_v1.json")).read_text())


def bind(sha, file):
    if sha != hashlib.sha256((BASE / file).read_bytes()).hexdigest():
        raise ValueError(f"changed file {file}")


def close(a, b, eps=1e-13):
    if not math.isfinite(a) or abs(a - b) > eps:
        raise ArithmeticError((a, b))


def contrasts(data, metric):
    for item in data.values():
        lhs, rhs = item["difference"]
        v = []
        for i, s in enumerate(SEEDS):
            observed = metric(s, lhs) - metric(s, rhs)
            close(observed, item["seeds"][i])
            v.append(observed)
        close(sum(v) / 3, item["gain"])
        lo, hi = item["interval"]
        assert lo <= hi and item["adjusted_lower"] <= lo
        assert item["support"] == (item["adjusted_lower"] > 0)


def support():
    original = read("../policies")
    lock = read("support_lock")
    bind(lock["parent"], "../policies_v1.json")
    for file, digest in lock["code"].items():
        bind(digest, file)
    assert lock["roster"] == original["train"] and lock["updates"] == 192
    states = {}
    total = 0
    for seed in SEEDS:
        for arm in "CMTUES":
            tag = str(seed) + arm
            key = str(seed) + "AH" + arm
            if arm in "ES":
                item = original["rules"][key]
                states[tag] = item["model"]
            else:
                item = lock["models"][tag]
                states[tag] = item["state"]
                assert item["parent"] == original["rules"][str(seed) + "AHE"]["parent"]
                t = item["training"]
                assert t["min_actions"] == 97812 and t["active"] == [15808] * 5
                if arm in "CM":
                    assert t["min_scaled"] >= 5 / 25344 - 1e-15
                assert t["replay_gap"] < 1e-12
                total += sum(t["active"])
            assert item["plans"]["flex"]["nodes"] == [STOP] * 4
    assert total == 948480 and len(set(states.values())) == 18
    data = read("support_result")
    bind(data["lock"], "support_lock_v1.json")
    bind(data["script"], "score_support.py")
    for stage, d in data["panels"].items():
        assert d["meta"] == read("../eval_" + stage)["meta"]
        assert len(d["individual"]) == 18
        for stem, mean in d["average"].items():
            j = 0
            for seed in SEEDS:
                val = d["individual"][str(seed) + stem]
                close(val["flex"], val["now"])
                j += val["flex"] / 3
            assert all(
                mean["flex"][key] == 0
                for key in ("mean_purchases", "mean_bits", "mean_credits")
            )
            close(j, mean["flex"]["J"])

        def metric(s, k, table=d["individual"]):
            return table[str(s) + "AH" + k]["flex"]

        if stage == "final":
            contrasts(d["comparisons"], metric)
    assert {
        k for k, v in data["panels"]["final"]["comparisons"].items() if v["support"]
    } == {"C-E"}
    flow = read("check")
    assert (
        flow["oracle_checks"] == 25
        and max(v["gap"] for v in flow["results"].values()) < 1.31e-18
    )
    synth = read("cpu")
    assert (
        len(synth["cases"]) == 5
        and max(v["jac_gap"] for v in synth["cases"]) < 2.27e-14
    )
    return states, original


def pricing(states):
    lock = read("pricing/price_lock")
    for field, file in (
        ("entry", "thresholds.py"),
        ("code", "price_grid.py"),
        ("plan", "PLAN_ZH.md"),
    ):
        bind(lock[field], "pricing/" + file)
    assert lock["base"] == 1 << 36
    points = 0
    for k, tag in states.items():
        model = lock["models"][k]
        assert (
            model["model"] == tag
            and len(model["roots"]) == 4
            and len(model["rules"]) == 7
        )
        assert model["rules"][-1] == [STOP] * 4
        if k.endswith("C"):
            assert model["rules"][4] == model["rules"][5] == [STOP, V, STOP, V]
        for r in model["roots"]:
            points += r["evaluated"]
            assert r["pure"]["bounds"][0] <= r["private"]["bounds"][1]
            for mode in ("pure", "private"):
                p = r[mode]
                a, b = p["bounds"]
                assert (
                    b == a + 1 and p["status"] == "switch" and p["end_signs"] == [1, -1]
                )
                assert p["nominal_bounds"][1] < 0 and not p["nominal_enter"]
                for n, relative in zip((a, b), p["relative"], strict=True):
                    close(32 * math.log(n / (1 << 36)), relative)
    assert points == 4067
    score = read("pricing/price_score")
    critical = read("pricing/break_even")
    for d in (score, critical):
        bind(d["lock"], "pricing/price_lock_v1.json")
    assert critical["bootstrap"] == 32768 and critical["seed"] == 913527
    for stage in ("train", "validation", "final"):
        for val in score[stage].values():
            for i, row in enumerate(val["mean"]):
                for col in range(2):
                    close(sum(seed[i][col] for seed in val["seeds"]) / 3, row[col])
            if stage == "final":
                mean = val["mean"]
                assert mean[4][0] > 0 > mean[5][0] and max(x[1] for x in mean[:-1]) < 0
        e = critical[stage]
        for item, a, idx, c in (
            ("half", 0.5, 4, 0),
            ("three_quarters", 0.75, 5, 0),
            ("full", 1.0, 4, 1),
            ("relative_price", e["relative_price"]["point"], None, None),
        ):
            poly = sum(
                v * math.exp(6 * a * i / 32) for i, v in enumerate(e["coefficients"])
            )
            close(poly, 0 if idx is None else e[item]["point"])
            if idx is not None:
                close(poly, score[stage]["C"]["mean"][idx][c])


def transfer(states, original):
    data = read("transfer/no_refit")
    for field, path in (
        ("parent", "../policies_v1.json"),
        ("coverage", "support_lock_v1.json"),
        ("implementation", "transfer/test_corpus.py"),
        ("plan", "transfer/PLAN_ZH.md"),
    ):
        bind(data[field], path)
    assert data["roster"]["actors"] == 24 and data["requests"] == 2880
    for seed in SEEDS:
        assert data["roles"][str(seed) + "AHC"] == states[str(seed) + "C"]
        for stem in ("AHE", "BHE", "AFE", "AHS"):
            name = str(seed) + stem
            assert data["roles"][name] == original["rules"][name]["model"]
    contrasts(
        data["comparison"], lambda seed, stem: data["individual"][str(seed) + stem]["J"]
    )
    assert {k for k, v in data["comparison"].items() if v["support"]} == {"anchor"}
    a = data["average"]
    aa, ab, ba, bb = (a[k]["J"] for k in ("AHE", "AB", "BA", "BHE"))
    for name, estimate in (
        ("reference", (aa - ab + ba - bb) / 2),
        ("learning", (aa - ba + ab - bb) / 2),
        ("residual", aa - a["COPY"]["J"]),
        ("whole", aa - a["BASE"]["J"]),
    ):
        close(estimate, data["diagnostic"][name]["value"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    s, o = support()
    pricing(s)
    transfer(s, o)
    print("18 endpoints, 72 prices, 4067 evaluations, two populations checked")
