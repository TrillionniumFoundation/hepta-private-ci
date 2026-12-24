"""Audit retained identities and derive all headline panels without fitting."""

import json
from itertools import product
from pathlib import Path
from statistics import mean, median, stdev

HERE = Path(__file__).resolve().parent
SEEDS = [11, 37, 83, 127, 211]


def read(name):
    return json.loads((HERE / (name + ".json")).read_text())


def rows(name, group, expected):
    records = [json.loads(line) for line in (HERE / (name + ".jsonl")).read_text().splitlines()]
    chosen = {(r[group] if group else "", r["seed"]): r for r in records}
    if len(records) != len(chosen) or set(chosen) != set(product(expected, SEEDS)):
        raise ValueError(name + " panel incomplete")
    return chosen


def require(ok):
    if not ok:
        raise ValueError("experiment consistency check")


def signals(fixed, names):
    data = rows("probes", "task", names)
    print("Layer one probes | accuracy %")
    for task, mode in product(names, ("hx", "write")):
        panel = [data[task, seed]["arms"][mode] for seed in SEEDS]
        for rec, seed in zip(panel, SEEDS):
            ref = fixed[task, seed]
            require(
                rec["replay"] == ref["arms"][mode]["predictions"] and rec["eval"] == ref["eval"]
            )
        print(
            task,
            mode,
            {
                m: round(100 * mean(r["correct"][m] / r["eval"] for r in panel), 3)
                for m in panel[0]["correct"]
            },
        )
    observed = read("observe")
    require(observed["profile"]["control_sha256"] == read("phase")["fast"]["control_sha256"])
    obs = observed["rows"]
    require(len(obs) == len(fixed) and set((o["task"], o["seed"]) for o in obs) == set(fixed))
    codes = {
        mode + str(k) for mode, k in product(["signed", "linear", "power"], [8, 12, 16, 20, 24])
    }
    for o in obs:
        ref = fixed[o["task"], o["seed"]]
        require(o["fp32_replay"] == ref["arms"]["write"]["predictions"])
        require(set(o["checks"]) == codes and o["points"] == 8 * 24 * ref["eval"])
    print("Wire | positions, entries", sum(o["points"] for o in obs), sum(o["events"] for o in obs))
    for k in obs[0]["checks"]:
        print(
            k,
            {
                a: sum(r["checks"][k][a] for r in obs)
                for a in ("false_contact", "false_event", "missed_event", "changed")
            },
        )


def sequence(source):
    replay = read("stream")
    data = replay["rows"]
    require(replay["source"] == source and len(data) == 30)
    require({(r["fold"], r["seed"]) for r in data} == set(product(range(6), SEEDS)))
    for r in data:
        require(len(r["stages"]) == 6 and r["bytes"] == 313432)
        for t in r["stages"]:
            require(t["max_logit"] < 1e-8 and t["scores"]["cumulative"] == t["scores"]["joint"])
            require(
                all(
                    len(values) == 6 and all(0 <= v <= 50 for v in values)
                    for values in t["scores"].values()
                )
            )
    print("Sequential | arrival, earlier, initial at end, final all, forgetting pp")
    for arm in data[0]["stages"][0]["scores"]:
        rows = [[t["scores"][arm] for t in r["stages"]] for r in data]
        metrics = [
            mean(r[i][i] for r in rows for i in range(1, 6)),
            mean(mean(r[i][:i]) for r in rows for i in range(1, 6)),
            mean(r[5][0] for r in rows),
            mean(mean(r[5]) for r in rows),
            mean(r[i][i] - r[5][i] for r in rows for i in range(5)),
        ]
        print(arm, *(round(2 * m, 3) for m in metrics))
    edits = [t for r in data for t in r["stages"][1:]]
    print("Max score error", max(t["max_logit"] for r in data for t in r["stages"]))
    print(
        "CPU ms incremental/raw/cached solve",
        *(
            1000 * median(t[k] for t in edits)
            for k in ("update_cpu", "raw_cpu", "cached_solve_cpu")
        ),
    )
    print("Paired raw / incremental", median(t["raw_cpu"] / t["update_cpu"] for t in edits))


def results():
    names = ["pen", "digits", "speech"]
    fixed = rows("classification", "task", names)
    stop = rows("stopping", "task", names + ["har"])
    edit = rows("adaptation", "fold", range(6))
    stats = rows("retention", "fold", range(6))
    lm = rows("characters", None, [""])
    require(
        read("inventory")["tip_manifest_sha256"] == read("branch_sources")["tip_manifest_sha256"]
    )
    print("Fixed budget | arm | parameters | accuracy % +/- seed SD | median wall s")
    for task in names:
        group = [fixed[task, s] for s in SEEDS]
        for r in group:
            require(
                len(r["arms"]) == 12
                and r["epochs"] == 18
                and r["source"] == stop[task, r["seed"]]["source"]
            )
            require(all(v["correct"] / r["eval"] == v["acc"] for v in r["arms"].values()))
            require(all(v["inverse_error"] < 1e-10 for v in r["arms"]["write"]["hidden"]))
        for arm in sorted(group[0]["arms"]):
            data = [r["arms"][arm] for r in group]
            acc = [100 * v["acc"] for v in data]
            print(
                task,
                arm,
                data[0]["params"],
                f"{mean(acc):.3f} +/- {stdev(acc):.3f}",
                f"{median(v['wall'] for v in data):.4f}",
            )
        print(
            "clamped accuracy %",
            mean(100 * r["arms"]["hx"]["clamp_correct"] / r["eval"] for r in group),
        )
        print(
            "paired BP/write wall ratio",
            median(r["arms"]["hx"]["wall"] / r["arms"]["write"]["wall"] for r in group),
        )
    print("Stopping | arm | validation reached | held out % | median wall s | BP epochs")
    for task in names + ["har"]:
        group = [stop[task, s] for s in SEEDS]
        for r in group:
            require(len(r["arms"]) == 8)
            for v in r["arms"].values():
                require(all(row[1] < r["target"] for row in v["history"][:-1]))
                require(
                    v["met"] == (v["history"][-1][1] >= r["target"])
                    and v["eval"] == v["correct"] / r["sizes"][-1]
                )
        for arm in sorted(group[0]["arms"]):
            data = [r["arms"][arm] for r in group]
            print(
                task,
                arm,
                sum(v["met"] for v in data),
                f"{100*mean(v['eval'] for v in data):.3f}",
                f"{median(v['wall'] for v in data):.4f}",
                [v["history"][-1][0] for v in data],
            )
    print("Adaptation | new % | old % | median wall ms")
    for group, arms in [(edit, 6), (stats, 5)]:
        for key, r in group.items():
            require(len(r["arms"]) == arms)
            require(r.get("source", r.get("corpus")) == fixed["speech", key[1]]["source"])
        for arm in sorted(next(iter(group.values()))["arms"]):
            data = [r["arms"][arm] for r in group.values()]
            require(all(0 <= v["new"] <= 50 and 0 <= v["old"] <= 250 for v in data))
            if group is stats:
                require(max(v["replay_error"] for v in data) < 1e-11)
            print(
                arm,
                f"{2*mean(v['new'] for v in data):.3f}",
                f"{.4*mean(v['old'] for v in data):.3f}",
                f"{1000*median(v['wall'] for v in data):.2f}",
            )
    print("Moment setup CPU s", median(r["build_cpu"] for r in stats.values()))
    print("LM | mean bits | seed SD | median wall s")
    for arm in sorted(next(iter(lm.values()))["arms"]):
        data = [r["arms"][arm] for r in lm.values()]
        require(max(v["prefix_difference"] for v in data) < 1e-6)
        bpc = [v["test_bpc"] for v in data]
        print(arm, f"{mean(bpc):.5f} {stdev(bpc):.5f} {median(v['wall'] for v in data):.3f}")
    for name, result in read("sparse").items():
        for mode, data in result["modes"].items():
            if mode != "momentum":
                require(abs(data["test"] - read(name)[mode + "128"]["test_bpc"]) < 1e-9)
                require(abs(data["objective"] - read(name)[mode + "128"]["last"]) < 1e-5)
            print(name, mode, "bits, optimizer CPU s", data["test"], median(data["train_cpu"]))
    dense = read("deployment")
    packed = read("pair")["records"]
    for records in [dense, packed]:
        require(
            len(records) == len(fixed)
            and set((r["task"], r["seed"]) for r in records) == set(fixed)
        )
        for r in records:
            base = fixed[r["task"], r["seed"]]
            direct = base["arms"]["write"]
            require(
                r["original_sha"] == direct["predictions"] and r["correct"] == direct["correct"]
            )
            require(
                r["rows"] == base["eval"]
                and (
                    r["changed"]
                    if records is packed
                    else r["q30_disagree"] + r["original_fp32_disagree"]
                )
                == 0
            )
    print(
        "HIA prediction count, channel calls",
        sum(r["rows"] for r in dense),
        sum(r["per_pass"] for r in dense),
    )
    print("Q30/C median", median(r["hia_cpu_median"] / r["ref_cpu_median"] for r in dense))
    for name in ["cubic", "packed_c", "c"]:
        print("packed/" + name, median(r["cpu"]["packed"] / r["cpu"][name] for r in packed))
    a, b, c, d = read("phase")["runs"]
    require(
        [[len(v) for v in r["crossings"]] for r in (a, b, c, d)]
        == [[0, 0], [10, 10], [10, 10], [10, 0]]
    )
    print(
        "event time refinement difference",
        max(abs(u - v) for s, t in zip(b["crossings"], c["crossings"]) for u, v in zip(s, t)),
    )
    signals(fixed, names)
    sequence(fixed["speech", SEEDS[0]]["source"])


if __name__ == "__main__":
    results()
