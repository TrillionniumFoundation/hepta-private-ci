"""Recheck group prices and frozen eligibility without privileged data."""
from verify_spoken import read, sources, require
from verify_tower import close

NAMES = ["base"]+[a+str(j) for a in ("plain","fixed","budget") for j in (1,2,4)]
EPS = 1.e-12


def check_aggregate(d, phase):
    sources(d)
    r = read("tower-budget-"+phase+".json")["scores"]["base"]
    require(d["n"] == 8 and d["phase"] == phase and len(d["edits"]) == 64 and
            d["replay"] == dict(text=152, feedback=64, policy=72, leaves=584))
    outcomes = {}
    for task in ("tree", "direct"):
        keys = ["hard_direct"] if task == "direct" else ["hard_fixed","hard_budget"]
        group = "quality" if task == "tree" else "initial"
        base = d["summaries"]["base"]
        choices = dict(plain="base", protected="base")
        for name in NAMES:
            row = d["summaries"][name]
            tests = d["pairs"][name]
            t = tests[task]
            diff = tests["contrast"]
            for k in keys:
                close(base[k]["ce"], r[k]["ce"])
                close(row[k]["ce"] - base[k]["ce"], diff[k]["change"])
                close(row[k]["mean"] - base[k]["mean"], diff[k]["mean"])
                require(diff[k]["wins"] + diff[k]["losses"] <= 8 and
                        diff[k]["worst"]-EPS <= diff[k]["change"] <= diff[k]["best"]+EPS)
            close(row["fee"], base["fee"])
            close(row["stop"], base["stop"])
            close(row[group][0], base[group][0])
            for x, y, z in zip(row[group], base[group], t["quality_change"], strict=True):
                close(x-y, z)
            gain = min(diff[k]["change"] for k in keys)
            worst = min(diff[k]["worst"] for k in keys)
            close(gain, t["minimum_gain"])
            close(worst, t["worst"])
            allowed = gain > EPS and min(t["quality_change"]+[worst]) >= -EPS
            require(allowed == t["admissible"])
            for k, old in choices.items():
                if (k == "plain" or allowed) and gain > d["pairs"][old][task]["minimum_gain"]+EPS:
                    choices[k] = name
            if phase == "training":
                require(sum(d["sizes"][name]["clipped"]) == 0)
        outcomes[task] = choices
    return outcomes


def verify():
    train = read("terminal-edit-training.json")
    ev = read("terminal-edit-evaluation.json")
    choices = check_aggregate(train, "training")
    check_aggregate(ev, "evaluation")
    require(train["decisions"] == ev["decisions"] == choices and ev["edits"] == train["edits"] and not ev["dual"])
    for k, d in train["dual"].items():
        close(d["lower"], train["summaries"][k+"4"]["hard_"+k]["ce"])
        close(d["upper"]-d["lower"], d["gap"])
        require(d["gap"] >= -EPS and 0 < d["iterations"] <= 64)
        for _, x, y in d["trace"]:
            require(x <= d["lower"]+EPS and y >= d["upper"]-EPS and x <= y+EPS)
    for k in ("direct","tree"):
        a = choices[k]["protected"]
        print(k, a, ev["pairs"][a][k])


if __name__ == "__main__":
    verify()
