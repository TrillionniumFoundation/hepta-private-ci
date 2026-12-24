"""Check teacher identity, rank bounds, finite precision and both projected layers."""

from review import N, SEEDS, fingerprint, rows, require, merge, mean, median


def check():
    initial = rows("program")
    adjusted = rows("centered")
    key = lambda v: (v["task"], v["seed"])
    a, b = [{key(v): v for v in records} for records in (initial, adjusted)]
    require(len(initial) == len(adjusted) == len(a) == len(b) == 25)
    require(set(a) == set(b) == {(t, s) for t in [*N, "fusion"] for s in SEEDS})
    standard = merge("write")["raw"]
    total = 0
    for (task, seed), p in a.items():
        c = b[task, seed]
        teacher = p["teacher"]
        fingerprint(teacher["pred"])
        require(c["teacher"] == teacher and p["source"] == c["source"] and p["condition"] < 2)
        require(teacher == a[task, 11]["teacher"])
        if task == "fusion":
            target = standard[SEEDS.index(seed)]["AIVT"]
            require(teacher == {k: target[k] for k in teacher})
        else:
            require(p["sizes"][1] == N[task])
        total += p["sizes"][1]
        require(len(p["arms"]) == 4 and p["rank24"] == c["widths"][0]["reference"])
        require([d["width"] for d in c["widths"]] == ([24, 40] if task == "fusion" else [24]))
        for v in c["widths"]:
            res = v["projection"]
            require(res["train_discrepancy"] <= res["bound"] + 1e-10 and len(v["arms"]) == 5)
            for i, d in enumerate(v["arms"]):
                require(abs(0.025 * 10**-i - d["eps"]) < 1e-10)
                require(d["linearization"] < 1e-4 and d["cpu_fit"] > 0)
                if d["changed"] == 0:
                    require(d["score"] == v["reference"])
        exact = c["widths"][-1]
        require(exact["teacher_max"] < 1e-9 and exact["reference"] == teacher)
        require(all(v["score"] == teacher for v in exact["arms"][2:]))
    print("matched", total, "condition", a["digits", 11]["condition"])
    for i in range(4):
        print(
            "ordinary",
            i,
            sum(v["arms"][i]["changed"] for v in initial),
            sum(v["arms"][i]["single_changed"] for v in initial),
            max(v["arms"][i]["max_single"] for v in initial),
        )
    for i in range(5):
        group = [v["widths"][-1]["arms"][i] for v in adjusted]
        print(
            "mixed",
            group[0]["eps"],
            sum(v["changed"] for v in group),
            max(v["max_error"] for v in group),
            max(v["linearization"] for v in group),
        )
    for t in [*N, "fusion"]:
        q = [a[t, s] for s in SEEDS]
        stats = [v["teacher"]["test"] for v in q]
        n = N.get(t, 288)
        print(
            t,
            "teacher, rank24, refit .25, refit .025, setup, write",
            round(mean(stats) * 100 / n, 3),
            round(q[0]["rank24"]["test"] * 100 / n, 3),
            *[round(100 * mean(v["arms"][i]["refit"]["test"] for v in q) / n, 3) for i in (0, 1)],
            median(v["setup_cpu"] for v in q),
            median(v["arms"][0]["cpu_write"] for v in q)
        )


if __name__ == "__main__":
    check()
