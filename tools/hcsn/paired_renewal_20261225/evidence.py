"""Check stored outcomes without external data, GPU, HIA toolchain or PyTorch."""

import hashlib
import json
import math
from pathlib import Path
import statistics
import random

import numpy as np

from summarize import intervals

ROOT = Path(__file__).resolve().parent


def read(name):
    obj = json.loads((ROOT / f"{name}.json").read_bytes())
    json.dumps(obj, allow_nan=False)
    return obj


def check(value):
    if not value:
        raise ValueError("inconsistent evidence")


def bits(s):
    return np.unpackbits(np.frombuffer(bytes.fromhex(s), dtype="u1"))[:2264].astype(
        bool
    )


def hearing(name):
    d = read(name)
    a, b = bits(d["speaker4"]), bits(d["speaker5"])
    check(
        d["sizes"] == [7158, 998, 2264]
        and d["four"] == a.sum() == 900
        and d["five"] == b.sum() == 940
    )
    check(not (a & b).any() and len(d["records"]) == 30)
    results = {}
    for arm in sorted(set(t["arm"] for t in d["records"])):
        rows = [t for t in d["records"] if t["arm"] == arm]
        check([r["seed"] for r in rows] == [113, 227, 349])
        bp = arm in ("lif", "attention", "bp")
        if not bp:
            check(
                len({r["decisions"] for r in rows})
                == len({r["shuffled_decisions"] for r in rows})
                == 1
            )
        for r in rows:
            hits = bits(r["decisions"])
            shuffled = bits(r["shuffled_decisions"])
            check(
                hits.sum() == r["official"]
                and hits[a].sum() == r["four"]
                and hits[b].sum() == r["five"]
            )
            check(
                hits[a | b].sum() == r["new"] and shuffled[a | b].sum() == r["shuffled"]
            )
            check(
                len(r["history"]) == (12 if bp else 4)
                and 0 < r["history"][-1][1] <= r["seconds"]
            )
            check(all(0 <= s <= 998 for s, t in r["history"]))
        scores = {
            k: statistics.mean([r[k] for r in rows]) / n
            for k, n in [
                ("official", 2264),
                ("four", 900),
                ("five", 940),
                ("new", 1840),
                ("shuffled", 1840),
            ]
        }
        scores["validation"] = (
            statistics.mean(max(u for u, t in r["history"]) for r in rows) / 998
        )
        for target in [70, 80]:
            times = [
                next(
                    (
                        t if bp else r["seconds"]
                        for u, t in r["history"]
                        if u * 100 >= 998 * target
                    ),
                    None,
                )
                for r in rows
            ]
            scores["time_to_" + str(target)] = times
        scores["seconds"] = statistics.median(r["seconds"] for r in rows)
        scores["parameters"] = rows[0]["parameters"]
        results[arm] = scores
    check(len(results) == 10)
    return results


def video():
    d = read("extended")
    v = read("trajectory")
    check(len(d["records"]) == 24 and len(v["rows"]) == 9 and v["rbf_extra"] == 526)
    check(max(v["decoded"], v["replay"]) < 1e-12)
    sections = np.repeat(np.arange(11), 48)
    flags = np.tile(np.arange(48) >= 36, 11)
    target = np.arange(528) % 6
    # Two documented source failures, both in the first unfamiliar script of actor 1076.
    keep = ~((sections == 8) & np.isin(np.arange(528) % 48, [40, 41]))
    sections, flags, target = [p[keep] for p in [sections, flags, target]]
    check(
        hashlib.sha256(target.astype("<i8").tobytes()).hexdigest()
        == d["metadata"]["digests"]["target"]
    )

    def score(s, y, who):
        pred = np.array(list(map(int, s)))
        check(len(pred) == len(y) and pred.max() <= 5)
        return [int(((pred == y) & (who == i)).sum()) for i in sorted(set(who))]

    for r in d["records"]:
        seq = np.array(list(r["predictions"]))
        for novel, key in [(False, "familiar"), (True, "novel")]:
            mask = flags == novel
            check(score(seq[mask], target[mask], sections[mask]) == r[key])
            if r["arm"] == "rbf":
                check(
                    "".join(seq[mask])
                    == v["rows"]["raw"]["extra_new" if novel else "extra"][
                        "predictions"
                    ]
                )
    for part, den in [("familiar", 36), ("novel", 12)]:
        by_arm = {
            k: np.mean([r[part] for r in d["records"] if r["arm"] == k], 0) / den
            for k in d["summary"]
        }
        for k, val in by_arm.items():
            m = d["summary"][k][part]
            check(
                intervals(by_arm["hx_write"], val) == m["write_minus"]
                and math.isclose(val.mean(), m["score"])
            )
    for k, den in [("first", 18), ("first_new", 6), ("extra", 36), ("extra_new", 12)]:
        if k.startswith("first"):
            y = np.arange(16 * den) % 6
            actors = [v for v in range(1001, 1092) if v not in (1008, 1019, 1076)]
            random.Random(1224).shuffle(actors)
            who = np.repeat(actors[64:80], den)
        else:
            mask = flags == (k == "extra_new")
            y, who = target[mask], sections[mask]
        for r in v["rows"].values():
            row = r[k]
            hits = score(row["predictions"], y, who)
            check(hits == row["hits"] and row["score"] == sum(hits) / (den * len(hits)))
            check(
                intervals(
                    np.array(v["rows"]["pair"][k]["hits"]) / den, np.array(hits) / den
                )
                == row["pair_minus"]
            )
    return sum(r["replayed"] for r in d["records"])


def editing():
    s = read("solver")
    check(len(s["records"]) == 60 and s["speed_error"] < 1e-12)
    result = {}
    for arm in ("cubic", "dc_bp", "full_bp"):
        rows = [r for r in s["records"] if r["method"] == arm]
        check(len(rows) == 20 and all((r["final"] <= 0.001) == r["hit"] for r in rows))
        result[arm] = dict(
            hits=sum(r["hit"] for r in rows),
            median=statistics.median(r["seconds"] for r in rows),
        )
    return result


def deployment():
    gpu = read("cuda_result")
    host = read("cuda_input")
    h = read("pair")
    for name, digest in [
        ("pair.hepta", h["source"]),
        ("paired.cu", read("resources")["desktop"]["source_sha256"]),
        ("har113.json", read("deploy")["model_sha256"]),
    ]:
        check(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest)
    check(gpu["correct"] == h["har"]["correct"] == host["correct"] == 2630)
    check(
        gpu["changed"] == h["har"]["changed"] == 0
        and gpu["updated_ce"] < gpu["initial_ce"]
    )
    check(gpu["max_weight_grad_sum"] < 3e-5 and gpu["max_input_grad"] < 2e-6)
    check(max(h["har"]["decoder_max_by_layer"]) <= h["har"]["conditional_limit"])
    check(
        all(
            r["kernel_submissions"] == 0 and r["confirmed_absent"]
            for r in read("resources")["colab"]
        )
    )
    return h["har"]["per_direction"]


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                physical=hearing("hearing"),
                mass=hearing("hearing_mass"),
                replayed=video(),
                solver=editing(),
                hia=deployment(),
            ),
            indent=2,
            allow_nan=False,
        )
    )
