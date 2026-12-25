"""Recompute timing totals, endpoint parity and in-sample dominance from aggregates."""
from verify_spoken import require, sources, read
from verify_tree import close, FITS

ARMS = ("on", "calendar", "first", "adaptive", "fraction", "joint")


def verify():
    root, r = read("tree-exit-plans.json"), read("tree-exit-evaluation.json")
    sources(root)
    sources(r)
    require(root["image"] == read("decision-build.json")["shared"])
    require(root["native"]["calls"] == 2*root["native"]["rows"])
    for name, n, m in (("train", 7680, 20), ("dev", 3072, 4), ("train_more", 11732, 20),
                       ("dev_more", 796, 4)):
        z = r["panels"][name]
        require(z["n"] == n and z["groups"] == m and z["missing"] == [0, 0, 0] and z["gap"] < 2.e-12)
        require(len(z["models"]) == len(FITS) == len(root["models"]))
        for model, fit in zip(z["models"], root["models"], strict=True):
            require(set(model) == set(ARMS))
            for k, data in model.items():
                end = data["voluntary"]
                delivery = data["delivered"]
                require(sum(end) == n and sum(delivery) == 4*n)
                require(delivery == [(4-t)*end[t]+sum(end[t+1:]) for t in range(4)])
                if name in ("train", "dev"):
                    close(data["reads"], sum((i+1)*a for i, a in enumerate(delivery))/(4*n))
                unit = data["heads"]
                require(data["mean"] <= 1.-sum(unit)/8.-max(unit)/2.-data["cost"]+1.e-12)
                require(len(unit) == 4 and min(unit) >= 0. and max(data["holdings"]) <= 1.)
                if name == "train":
                    require(data["delivered"] == fit["metrics"][k]["delivered"])
                    for j in ("ce", "reads", "cost", "mean"):
                        close(data[j], fit["metrics"][k][j])
            require(model["on"]["delivered"] == model["fraction"]["delivered"] == [n]*4 and
                    model["first"]["delivered"] == [4*n, 0, 0, 0])
            require(model["adaptive"]["cost"] <= model["on"]["cost"]+1.e-12 and
                    model["joint"]["cost"] <= model["on"]["cost"]+1.e-12)
            if name == "train":
                a = model["adaptive"]["ce"]
                require(a+2.e-12 >= max(fit["roots"]) and
                        model["joint"]["ce"]+2.e-12 >= max(v["ce"] for v in model.values()))
                require(fit["roots"].index(max(fit["roots"])) == fit["date"])
                close(model["calendar"]["ce"], max(fit["roots"]))
                for plan in fit["actions"].values():
                    require([len(z) for z in plan] == list(map(len, root["codes"])))
                    require(all(x.isascii() and x.isdecimal() for x in plan))
        for d in z["paired"].values():
            require(d["worst"] <= d["average"]+1.e-12 and d["average"] <= d["best"]+1.e-12 and
                    d["positive"]+d["negative"] <= m)
        print(name, n, "complete")


if __name__ == "__main__":
    verify()
