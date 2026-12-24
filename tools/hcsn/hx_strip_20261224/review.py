"""Replay aggregate metrics from the cross-frame and actor-disjoint panels (stdlib only)."""

import hashlib
import json
from pathlib import Path
import random
import re
from statistics import mean, median

from inventory import current_heads

HERE = Path(__file__).resolve().parent
SEEDS = (11, 37, 83, 127, 211)
N = {"digits": 450, "pen": 1495, "speech": 300, "har": 2947}
M = ["white_dual", "dual", "fresh", "hx", "attention", "lif", "tanh"]
X = ["white_call", "white_put", "white_reset_only", "diag_ssm", "tangent"]


def require(condition):
    if not condition:
        raise ValueError("panel check failed")


def read(s):
    return json.loads((HERE / (s + ".json")).read_text())


def rows(s):
    return [json.loads(t) for t in (HERE / (s + ".jsonl")).read_text().splitlines()]


def fingerprint(s):
    require(bool(re.fullmatch("[0-9a-f]{64}", s)))


def audit():
    a, b = read("r2_inventory"), read("r2_sources")
    require(a["head_tree_pairs_sha256"] == b["head_tree_pairs_sha256"])
    require(a["heads"] == len(current_heads()) and a["tip_commits"] == len(set(current_heads())))
    c = read("cohort_law")
    require(c["paired_replay"] < 1e-11 and c["chunk_equal"] and c["causal"] and c["delay_equal"])
    require(max(c["semigroup"]["max_spatial"]) < 2e-10 and c["semigroup"]["max_initial"] < 2e-10)
    require(all(p["mass_error"] < 1e-11 and p["min_mass"] >= -1e-12 for p in c["table"]))
    require(c["gradient"]["total"] == 128 and max(c["gradient"]["max_errors"].values()) < 1e-6)
    require(
        all(
            d["causal"] and d["inversion"] < 1e-12 and d["whitened"] < d["original"]
            for d in read("balance").values()
        )
    )
    k = read("stock")
    require(
        k["entries"] == 36 * 48 * sum(N.values()) * 5
        and k["conservation_checks"] == 8 * 48 * sum(N.values()) * 5
    )
    require(
        len(k["panels"]) == 20
        and all(v["changed"] == 0 and v["reference"] == v["integer"] for v in k["panels"])
    )
    print(
        "stock",
        k["entries"],
        k["conservation_checks"],
        sum(p["n"] for p in k["panels"]),
        max(p["max_score"] for p in k["panels"]),
    )


def populations():
    sources = {}
    for name in ["popridge", "bal_ridge", "poptrain", "bal_train"]:
        trials = rows(name)
        tasks = list(N) if "ridge" in name else list(N)[:-1]
        require(len(trials) == len(SEEDS) * len(tasks))
        for t in tasks:
            group = [r for r in trials if r["task"] == t]
            require(sorted(r["seed"] for r in group) == list(SEEDS))
            modes = sorted(group[0]["arms"])
            for r in group:
                require(r["eval"] == N[t] and r["epochs"] == (0 if "ridge" in name else 18))
                require(r["source"] == sources.setdefault(t, r["source"]))
                require(modes == sorted(r["arms"]))
                for v in r["arms"].values():
                    require(0 <= v["correct"] <= N[t] and v["cpu"] > 0)
                    fingerprint(v["pred"])
            print(
                name,
                t,
                {
                    k: round(100 * mean(r["arms"][k]["correct"] for r in group) / N[t], 3)
                    for k in modes
                },
            )
    return sources


def merge(kind):
    info = read("media")
    require(info["inputs"] == 1536 and info["actors"] == 80)
    require(info["decoder"] == hashlib.sha256((HERE / "media.py").read_bytes()).hexdigest()[:16])
    arms = {}
    for prefix, modes in [("fusion", M + (["raw"] if kind == "write" else [])), ("extra", X)]:
        data = sorted(rows(prefix + "_" + kind), key=lambda r: r["seed"])
        require([r["seed"] for r in data] == list(SEEDS))
        for r in data:
            require(
                r["manifest"] == info["manifest"] and r["epochs"] == (18 if kind == "fit" else 0)
            )
            require(set(r["arms"]) == set(modes))
            for mode, keys in r["arms"].items():
                arms.setdefault(mode, []).append(keys)
                want = {"AIVT", "A"}
                if kind == "write":
                    want |= {"IV", "I", "V", "T", "AIV", "script"}
                    require([keys["T"][j] for j in ("valid", "test", "transfer")] == [24, 48, 16])
                    require(0 <= keys["script"]["test"] <= 288)
                require(set(keys) == want)
                for k, v in keys.items():
                    fingerprint(v["pred"])
                    if k == "script":
                        continue
                    require(0 <= v["valid"] <= 144 and v["cpu_fit"] > 0)
                    for split, actors, n in [("test", "actors", 18), ("transfer", "new_actors", 6)]:
                        p = v[actors]
                        require(len(p) == 16 and sum(p) == v[split] and all(0 <= i <= n for i in p))
                all_ = keys["AIVT"]
                require(
                    all_["params"]
                    == {"raw": 0, "attention": 5052, "diag_ssm": 5094}.get(mode, 5046)
                )
                require(sum(all_["cross_actors"]) == all_["cross"][1])
                for j, (key, n) in enumerate(zip(["valid", "test", "transfer"], [144, 288, 96])):
                    require(all_[key] <= all_["cross"][j] <= all_[key] + 5 * n)
                    require(all(0 <= v[j] <= n for v in all_["mask"].values()))
    return arms


def cluster(pairs):
    # Collapse seeds first. Resample the same 16 actor indices for both comparators.
    require(len(pairs) == 16)
    rng = random.Random(5021)
    val = sorted(sum(rng.choices(pairs, k=16)) / 16 for _ in range(20000))
    return [round(n, 3) for n in (mean(pairs), val[499], val[19499])]


def paired(a, b, *, keys="AIVT", cross=False, transfer=False):
    out = []
    for j in range(16):
        key = "new_actors" if transfer else "actors"
        left = mean(v["AIVT"][key][j] for v in a)
        right = mean(v[keys]["cross_actors"][j] / 6 if cross else v[keys][key][j] for v in b)
        out.append(100 * (left - right) / (6 if transfer else 18))
    return cluster(out)


def aligned():
    for kind in ["fit", "write"]:
        arms = merge(kind)
        print(kind, "valid test transfer A cross maskA maskIV maskAIV CPU [I V IV AIV script]")
        for k in M + X + ([] if kind == "fit" else ["raw"]):
            ps = arms[k]
            a = [p["AIVT"] for p in ps]
            line = [
                mean(v["valid"] for v in a) / 1.44,
                mean(v["test"] for v in a) / 2.88,
                mean(v["transfer"] for v in a) / 0.96,
                mean(v["A"]["test"] for v in ps) / 2.88,
                mean(v["cross"][1] for v in a) / 17.28,
            ]
            line.extend(mean(v["mask"][m][1] for v in a) / 2.88 for m in ["A", "IV", "AIV"])
            line.append(median(v["cpu_fit"] for v in a))
            if kind == "write":
                line.extend(
                    mean(v[m]["test"] for v in ps) / 2.88 for m in ["I", "V", "IV", "AIV", "script"]
                )
            print(k, *[round(x, 3) for x in line])
        if kind == "fit":
            a = arms["white_dual"]
            for k in [
                "attention",
                "lif",
                "dual",
                "tangent",
                "white_call",
                "white_put",
                "white_reset_only",
                "diag_ssm",
                "fresh",
            ]:
                print("paired", k, paired(a, arms[k]), paired(a, arms[k], transfer=True))
            print("paired A", paired(a, a, keys="A"), "cross", paired(a, a, cross=True))


if __name__ == "__main__":
    audit()
    populations()
    aligned()
