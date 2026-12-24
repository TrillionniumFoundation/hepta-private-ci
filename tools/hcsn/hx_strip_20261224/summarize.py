"""Audit retained identities and derive all headline panels without fitting."""

import hashlib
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


def sensor_results(stop):
    panels = rows("sensors", None, [""])
    print("Raw 128 frames | arm, window mean, SD, person mean")
    for (_, seed), r in panels.items():
        require(r["source"] == stop["har", seed]["source"] and len(r["arms"]) == 15)
    for arm in next(iter(panels.values()))["arms"]:
        data = [r["arms"][arm] for r in panels.values()]
        for v in data:
            people = v["by_subject"]
            require(len(people) == 9 and sum(n for _, n in people) == 2947)
            require(
                sum(hr for hr, _ in people) == v["correct"]
                and all(0 <= hr <= n for hr, n in people)
            )
            require(v["d"] == (12 if arm == "raw" else 48))
        acc = [100 * v["correct"] / 2947 for v in data]
        per_subject = mean(100 * hr / n for v in data for hr, n in v["by_subject"])
        print(arm, *(round(q, 3) for q in (mean(acc), stdev(acc), per_subject)))


def consistency():
    base, related = read("inventory"), read("branch_sources")
    for key in ("tip_manifest_sha256", "head_tree_pairs_sha256"):
        require(base.get(key) == related.get(key))
    require("head_tree_pairs_sha256" in base)
    snapshot = (HERE / "heads.txt").read_bytes()
    require(
        hashlib.sha256(snapshot).hexdigest()
        == "de72bab9b0f6de2b4f86967b51a1a5d8439185c54741743fee4d3329671fd30d"
    )
    require(
        len(snapshot.splitlines()) == base["heads"]
        and len(set(snapshot.splitlines())) == base["tip_commits"]
    )
    op, g = read("operator"), read("gradients")
    require(op["new_slope"] > 0 > op["book_slope"] and 0 < op["weight"] < op["cap"])
    require(max(op["max_a7_error"], op["max_loss_error"]) < 1e-10 and op["rejected"] == 4)
    require(g["inverse_residual"] < 1e-12 and g["inverse_derivative_bounds"][1] < 0)
    require(
        max(g["max_errors"].values()) < 2e-7
        and g["unreachable_rejected"]
        and g["contact_and_chunk_and_causality"]
    )
    require(read("pair")["objects"][0] == op["native"]["object_sha256"])
    for name in ("mm", "factor"):
        path = read(name)["objective"]
        require(all(t <= s + 1e-6 for s, t in zip(path, path[1:])))
    for key in ("tiny", "novel"):
        values = read(key)
        require(values["mm128"]["increases"] == 0)
        for mode in ("mm128", "adam128", "adam512"):
            require(values[mode]["max_logit"] < 1e-7)
            require(abs(values[mode]["test_bpc"] - values[mode]["algebraic_bpc"]) < 1e-9)


def population_results(fixed, names):
    moving = read("indexed")
    renew = read("renewal")
    require(sum(v["points"] for v in moving) == 144 and sum(v["points"] for v in renew) == 72)
    for v in moving:
        require(
            max(v["max_generator"]) < 2e-7
            and v["max_joint_loss"] < 2e-11
            and v["max_boundary"] < 1e-13
        )
    for v in renew:
        require(v["errors"]["mass"] < 1e-9 and v["errors"]["renewal_count"] < 1e-9)
        require(v["errors"]["renewal_rate"] < 1e-9 and v["cascade"]["derivative_error"] < 2e-8)
    r = rows("population", "task", names)
    for key, v in r.items():
        require(v["source"] == fixed[key]["source"] and v["eval"] == fixed[key]["eval"])
        require(max(v["oracle"]) < 1e-11 and len(v["arms"]) == 4)
    print("Fresh population | accuracy %, seed SD, median CPU s")
    for task in names:
        for mode in ["linear", "cumulative", "single", "renewal"]:
            a = [r[task, s] for s in SEEDS]
            scores = [100 * v["arms"][mode]["correct"] / v["eval"] for v in a]
            print(
                task,
                mode,
                *(
                    round(q, 4)
                    for q in (
                        mean(scores),
                        stdev(scores),
                        median(v["arms"][mode]["cpu"] for v in a),
                    )
                ),
            )


def results():
    names = ["pen", "digits", "speech"]
    fixed = rows("classification", "task", names)
    stop = rows("stopping", "task", names + ["har"])
    edit = rows("adaptation", "fold", range(6))
    stats = rows("retention", "fold", range(6))
    lm = rows("characters", None, [""])
    consistency()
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
    sensor_results(stop)
    population_results(fixed, names)


if __name__ == "__main__":
    results()
