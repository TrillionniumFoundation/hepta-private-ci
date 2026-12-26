"""Check all frozen SHD cohorts and matched exposures, then count paired predictions offline."""

from hashlib import sha256
from pathlib import Path
import json
from statistics import median
import numpy as np
from soft_record import decode
from relation_results import check, read

SEEDS = (431, 773, 991)
ARMS = ("renew", "reset", "sigmoid", "linear", "option", "lowpass", "lif", "attention")


def evaluate():
    files = [
        "renewal_results.py",
        "renewal_valid.json",
        "shd_rev_index.json",
        "renewal_direct.json",
        "renewal_replay.json",
        "renewal_check.json",
        "renewal_cost.json",
        *[f"renewal_bp_{s}.json" for s in SEEDS],
    ]
    v = decode(read(files[1]))
    meta = read(files[2])
    y = decode(meta["labels"])
    who = decode(meta["people"])
    held = (who == 4) | (who == 5)
    assert (len(v), len(y), held.sum()) == (998, 2264, 1840)
    direct, fast, test, cost, *runs = map(read, files[3:])
    for r in (direct, fast, test, cost, *runs):
        check(r["source"])

    def verify(row):
        def score(key, target):
            d = row[key]
            pred = decode(d["pred"])
            assert (
                d["n"] == len(target)
                and pred.shape == target.shape
                and pred.dtype == np.uint8
                and pred.max() < 20
            )
            correct = pred == target
            assert d["hits"] == correct.sum()
            return correct

        val = score("valid", v)
        target = score("test", y)
        num = [int(target[who == i].sum()) for i in (4, 5)]
        assert row["test"]["held"] == num
        return dict(
            valid=int(val.sum()), all=int(target.sum()), held=sum(num), people=num
        ), target

    def summarize(rows):
        result = {}
        for arm, observations in rows.items():
            current = [verify(o)[0] for o in observations]
            result[arm] = dict(
                hits=current,
                held_percent=sum(k["held"] for k in current)
                * 100
                / (1840 * len(current)),
                versus_renew=[],
            )
            for a, b in zip(rows["renew"], observations, strict=True):
                x, z = verify(a)[1], verify(b)[1]
                result[arm]["versus_renew"].append(
                    [
                        [int((m & (who == i)).sum()) for m in (x & ~z, z & ~x)]
                        for i in (4, 5)
                    ]
                )
            times = observations[0]["seconds"]
            result[arm]["seconds"] = {
                k: median([t["seconds"][k]["cpu"] for t in observations]) for k in times
            }
        return result

    assert len(direct["rows"]) == 14
    fixed = {}
    for m in ("pca", "weighted"):
        f = {a["arm"]: [a] for a in direct["rows"] if a["method"] == m}
        assert set(f) == set(ARMS[:-1])
        assert (
            len({v[0]["p"] for v in f.values()}) == 1
            and max(v[0]["residual"] for v in f.values()) < 1e-9
        )
        fixed[m] = summarize(f)
    front = {r["arm"]: r for r in direct["rows"] if r["method"] == "pca"}
    by = {mode: {k: [] for k in ARMS} for mode in ("head", "end")}
    for s, r in zip(SEEDS, runs, strict=True):
        rows = r["rows"]
        assert s == r["seed"] and len(rows) == 16 and r["p"] == front["renew"]["p"]
        assert len({x["exposures"] for x in rows}) == 1
        for key in ARMS:
            grp = [x for x in rows if x["arm"] == key]
            assert len(grp) == 2 and {x["freeze"] for x in grp} == {True, False}
            assert len({x["train_features"] for x in grp}) == 1
            for x in grp:
                assert s == x["seed"] and x["encoder"] == (
                    4008 if key == "attention" else 1704
                )
                assert x["params"] == 7700 + (0 if x["freeze"] else x["encoder"])
                if key != "attention":
                    assert x["train_features"] == front[key]["features"]
                by["head" if x["freeze"] else "end"][key].append(x)
    assert len(fast["rows"]) == 3 and fast["p"] == front["renew"]["p"]
    replay = []
    for a, b in zip(fast["rows"], by["end"]["renew"], strict=True):
        assert all(
            a[k] == b[k] for k in ("arm", "seed", "freeze", "exposures", "params")
        )
        verify(a)
        replay.append(
            dict(
                seed=a["seed"],
                miss=[
                    int((decode(a[k]["pred"]) != decode(b[k]["pred"])).sum())
                    for k in ("valid", "test")
                ],
                loss_diff=max(
                    abs(x - y) for x, y in zip(a["loss"], b["loss"], strict=True)
                ),
                cpu=[x["seconds"]["learn"]["cpu"] for x in (b, a)],
            )
        )
    for trial in cost["records"]:
        methods = trial["methods"]
        for k, z in methods.items():
            assert len(z["cpu"]) == 9 and max(z["error"]) < 1e-7
            assert z["median_ns"] == median(z["cpu"])
            assert z["relative"] == methods["auto"]["median_ns"] / z["median_ns"]
    assert len(cost["boundary"]) == 6 and len(cost["reject"]) == 6
    for z in test["tests"].values():
        assert z["full"]["mass"] < 1e-9
        assert max(z[m]["dense"]["bp"] for m in ("renew", "reset")) < 1e-8
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in files},
        sizes=[int((who == i).sum()) for i in (4, 5)],
        direct=fixed,
        replay=replay,
        **{m: summarize(rows) for m, rows in by.items()},
    )


if __name__ == "__main__":
    print(json.dumps(evaluate(), allow_nan=False, separators=(",", ":")))
