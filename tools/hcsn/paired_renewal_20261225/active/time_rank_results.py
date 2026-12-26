"""Audit every rank path and reconstruct paired held-speaker decisions."""

from pathlib import Path
from hashlib import sha256
import sys, json
import numpy as np
from relation_results import read, check
from soft_record import decode


def run(folder):
    sources = {}

    def get(name):
        path = folder / name
        sources[name] = sha256(path.read_bytes()).hexdigest()
        return read(path)

    old = read("shd_rev_index.json")
    y = decode(old["labels"])
    who = decode(old["people"])
    held = np.isin(who, [4, 5])
    assert len(y) == 2264 and y.shape == who.shape
    data = get("time_rank_linear.json")
    spec = data["spec"]
    check(spec["source"])
    assert max(spec["exercise"]) < 1e-9 and spec["full_residual"] < 1e-9
    line = {}
    predictions = {}

    def evaluate(row, name):
        z = decode(row["pred"])
        assert z.shape == y.shape and z.max() <= 19
        hit = z == y
        predictions[name] = hit
        assert int(hit.sum()) == row["all"] and row["held"] == [
            int(hit[who == i].sum()) for i in (4, 5)
        ]
        return dict(
            official=float(hit.mean()),
            held=float(hit[held].mean()),
            by_actor=[float(hit[who == i].mean()) for i in (4, 5)],
        )

    def compare(a, b):
        left = predictions[a]
        right = predictions[b]
        return dict(
            first=int((held & left & ~right).sum()),
            second=int((held & ~left & right).sum()),
            difference=float(left[held].mean() - right[held].mean()),
        )

    assert set(spec["weights"]) == set(data["rows"])
    for name, row in data["rows"].items():
        line[name] = evaluate(row, name)
    for k, path in spec["paths"].items():
        trace = path["trace"]
        assert path["original_drift"] < 1e-8 and len(trace) == 9
        assert path["steps"] == dict(
            start=0, end=8, validation=max(range(9), key=lambda i: trace[i]["valid"])
        )
        assert all(q["step"] == j and q["residual"] < 1e-9 for j, q in enumerate(trace))
        for t, u in zip(trace, trace[1:]):
            assert min(u["min_a"], u["min_b"]) > 1e-10 and u["drift"] < 1e-10
            assert (
                t["right"] + 1e-10 >= u["left"]
                and u["left"] + 1e-10 >= u["right"]
                and u["right"] + 1e-10 >= spec["lower"]
            )
    methods = {}
    for k, feature in spec["coords"].items():
        x = get(f"time_rank_{k}.json")
        assert (
            x["feature"] == feature and x["source"] == spec["source"] and x["name"] == k
        )
        methods[k] = {}
        assert set(x["rows"]) == set(["unit", "speed", "lowpass", "warm", "sigmoid"])
        for tag, row in x["rows"].items():
            assert row["width"] == (192 if tag in ("unit", "speed") else 384)
            train = sum(row["clock"][p]["cpu"] for p in ("encode_train", "fit"))
            methods[k][tag] = dict(
                evaluate(row["test"], k + "/" + tag),
                valid=row["valid"] / 998,
                train=train,
                test=row["clock"]["test"]["cpu"],
            )
    contrasts = {}
    for init in ["weighted", "pca"]:
        for tag in ["", "/unit", "/speed", "/lowpass", "/warm", "/sigmoid"]:
            contrasts[init + tag] = compare(init + "_8" + tag, init + "_0" + tag)
    for k in methods:
        contrasts[k + "/extra"] = compare(k + "/warm", k + "/lowpass")
    sources[Path(__file__).name] = sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(
        source=sources,
        held=int(held.sum()),
        linear=line,
        features=methods,
        compare=contrasts,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
