"""Trace the predeclared splits, actor pairing, model identities and cost replay."""

import hashlib
import random
from review import HERE, SEEDS, merge, read, rows, require, mean, median, fingerprint


def diff(a, b, split="test"):
    n = 36 if split == "test" else 12
    paired = [
        100 * (mean(v[split]["actors"][i] for v in a) - mean(v[split]["actors"][i] for v in b)) / n
        for i in range(11)
    ]
    rng = random.Random(5021)
    values = sorted(sum(rng.choices(paired, k=11)) / 11 for _ in range(20000))
    return [round(v, 3) for v in (mean(paired), values[499], values[19499])]


def verify(v):
    fingerprint(v["pred"])
    for tag, n, m in (("test", 36, 0), ("transfer", 12, 2)):
        s = v[tag]
        require(
            s["planned"] == n * 11
            and s["available"] == n * 11 - m
            and s["complete"] == n * 11 - 3 * m
        )
        require(len(s["actors"]) == 11 and all(0 <= i <= n for i in s["actors"]))
        require(sum(s["actors"]) == s["correct"] <= s["available"])
        require(0 <= s["correct"] - s["complete_correct"] <= 2 * m)


def run():
    info = read("followup")
    require(info["inputs"] == 526 and info["verified_files"] == 528 and len(info["abstain"]) == 2)
    require(
        info["actors"] == 11
        and info["decoder"] == hashlib.sha256((HERE / "media.py").read_bytes()).hexdigest()[:16]
    )
    base = merge("fit")
    a = rows("holdout")
    bp = {v["seed"]: v["arms"] for v in a if "seed" in v}
    direct = {v["mode"]: v for v in a if "mode" in v}
    require(
        len(a) == 9
        and set(bp) == set(SEEDS)
        and set(direct) == {"raw", "tanh", "white_dual", "white_fresh"}
    )
    require(all(q["inputs"] == [read("media")["manifest"], info["manifest"]] for q in a))
    table = {}
    for k in ["attention", "lif", "white_dual", "fresh", "diag_ssm"]:
        table[k] = []
        for j, s in enumerate(SEEDS):
            v = bp[s][k]
            require(v["previous"] == base[k][j]["AIVT"]["pred"])
            verify(v)
            table[k].append(v)
    for k, r in direct.items():
        require(len(r["grid"]) == 36 and r["fixed"]["key"] == [0, 1, 1])
        i, j, l = r["selected"]["key"]
        require(9 * i + 3 * j + l == r["grid"].index(max(r["grid"])))
        for name in ["fixed", "selected"]:
            verify(r[name])
            table[k + "_" + name] = [r[name]]
    for k, g in table.items():
        known = mean(v["test"]["correct"] for v in g)
        novel = mean(v["transfer"]["correct"] for v in g)
        complete = mean(v["transfer"]["complete_correct"] for v in g)
        print(k, *[round(x, 3) for x in [known / 3.96, novel / 1.32, novel / 1.3, complete / 1.26]])
    for k in [
        "raw_fixed",
        "white_fresh_fixed",
        "tanh_fixed",
        "attention",
        "lif",
        "white_dual",
        "diag_ssm",
        "fresh",
    ]:
        print(
            "fixed dual minus",
            k,
            diff(table["white_dual_fixed"], table[k]),
            diff(table["white_dual_fixed"], table[k], "transfer"),
        )
    print("BP dual minus attention", diff(table["white_dual"], table["attention"]))
    seq = read("serial")["sequence"]
    require(len(seq) == 45)
    for mode, kind in {(r["mode"], r["kind"]) for r in seq}:
        g = sorted(
            [v for v in seq if (v["mode"], v["kind"]) == (mode, kind)], key=lambda v: v["seed"]
        )
        require([v["seed"] for v in g] == list(SEEDS))
        for r in g:
            want = bp[r["seed"]][mode] if kind == "fit" else direct[mode]["fixed"]
            require(want["pred"] == r["pred"])
        print(
            kind,
            mode,
            *[
                round(median(v[k][m] for v in g), 5)
                for k in ("fit", "query")
                for m in ("cpu", "wall")
            ]
        )
    inc = sorted(rows("incidence_first"), key=lambda r: r["seed"])
    require([r["seed"] for r in inc] == list(SEEDS))
    different = [
        (r["seed"], k, view)
        for i, r in enumerate(inc)
        for k, v in r["arms"].items()
        for view, w in v.items()
        if base[k][i][view]["pred"] != w["pred"]
    ]
    print("reduction order changes", different)
    require(len(different) == 4 and all(k == "white_dual" for _, k, _ in different))
    print("alternate score", mean(r["arms"]["white_dual"]["AIVT"]["test"] for r in inc) / 2.88)
    fused = read("fused")
    require(fused["object"] == read("stock")["object"] and len(fused["records"]) == 18)
    for k in ["torch", "c", "hia"]:
        g = [v for v in fused["records"] if v["engine"] == k]
        require(len(g) == 6 and all(v["max_score"] < 1e-4 for v in g))
        require(
            all(
                (v["pred"] == direct["white_dual"]["fixed"]["pred"]) == (v["changed"] == 0)
                for v in g
            )
        )
        print(
            k,
            "max changes",
            max(v["changed"] for v in g),
            "max discrepancy",
            max(v["max_score"] for v in g),
            *[round(median(v[u]["cpu"] for v in g), 5) for u in ("fit", "query")]
        )


if __name__ == "__main__":
    run()
