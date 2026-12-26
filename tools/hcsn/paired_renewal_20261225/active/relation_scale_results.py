"""Recheck every 160M entity and report paired runtime including common setup."""

from relation_results import check, read
from hashlib import sha256
from pathlib import Path
from statistics import median
import json, math


def timer(groups, tag):
    values = [g["clock"] for g in groups]

    def total(name):
        return sum(v[name][tag] for v in values)

    totals = {k: total(k) for k in values[0]}
    common = total("prepare") + total("train_features")
    write = total("write")
    bp = total("bp")

    def timing(v):
        setup = v["prepare"][tag] + v["train_features"][tag]
        return (setup + v["bp"][tag]) / (setup + v["write"][tag])

    ratios = list(map(timing, values))
    return dict(
        seconds=totals,
        common=common,
        fit_ratio=bp / write,
        train_ratio=(common + bp) / (common + write),
        write_faster=sum(r > 1 for r in ratios),
        min_med_max=[min(ratios), median(ratios), max(ratios)],
        first={
            k: median(timing(g["clock"]) for g in groups if g["first"] == k)
            for k in ["bp", "write"]
        },
    )


def split(groups):
    def gather(k):
        return [z for g in groups for z in g[k]]

    def facts(k):
        return [z for g in groups for z in g["write"][k]]

    arms = {}
    success = {}
    for tag in ("original", "bp", "entity", "binary", "smooth", "sigmoid", "override"):

        def values(k):
            return [z for g in groups for z in g["arms"][tag][k]]

        target = values("target")
        para = values("para")
        near = values("near")
        same = values("same")
        assert len(target) == len(groups) * 8 and all(
            isinstance(x, bool) for x in target
        )
        passed = []
        for t, p, n, s, margin in zip(
            target, para, near, same, values("margins"), strict=True
        ):
            assert all(math.isfinite(z) for z in margin)
            assert t == (margin[0] > 0) and p == sum(z > 0 for z in margin[1:])
            assert len(margin) == 3 and 0 <= n <= 10 and 0 <= s <= 3
            if tag == "original":
                assert n == 10 and s == 3
            passed.append(t and p == 2 and n == 10 and s == 3)
        success[tag] = passed
        arms[tag] = dict(
            main=sum(target),
            para=sum(para),
            near=sum(near),
            same=sum(same),
            all_rewrites=sum(t and p == 2 for t, p in zip(target, para, strict=True)),
            both=sum(passed),
            both_ids=[i for i, a in zip(gather("cases"), passed, strict=True) if a],
        )

    def paired(tag):
        return [
            sum(a and not b for a, b in zip(success[tag], success["bp"], strict=True)),
            sum(b and not a for a, b in zip(success[tag], success["bp"], strict=True)),
        ]

    for tag, r in arms.items():
        r["vs_bp"] = paired(tag)
    return dict(
        n=len(gather("cases")),
        known=sum(gather("known")),
        arms=arms,
        feasible=sum(facts("success")),
        min_certificate=min(facts("certificate")),
        num_corrections=sum(facts("iterations")),
        max_residual=max(gather("residual")),
        margin=min(g["write"]["min_margin"] for g in groups),
        key=[sum(row[k] for row in gather("key")) for k in range(16)],
        time={k: timer(groups, k) for k in ("cpu", "wall")},
    )


def run():
    d = read("relation_large.json")
    check(d["sources"])
    check({"relation_ids.json": d["ids"]})
    assert (
        d["weights"]
        == "29d2e457a664e41c12c735f20a36dc0956a665f614a54ce5db21a32e75965270"
    )
    ids = read("relation_ids.json")
    groups = d["groups"]
    assert len(groups) == 24 and d["batch"] == 8
    active = [x for g in groups for x in g["cases"]]
    assert (
        active == [r[0] for r in ids["dev"] + ids["test"]] and len(set(active)) == 192
    )
    for j, g in enumerate(groups):
        assert len(g["cases"]) == 8 and g["first"] == ("bp" if j % 2 else "write")
        assert all(
            len(bytes.fromhex(g[k])) == 32 for k in ("bp", "fit", "output", "features")
        )
        for w in ("success", "certificate", "iterations", "cap", "norm"):
            assert len(g["write"][w]) == 8
        for s, a, b in zip(
            g["write"]["success"],
            g["write"]["certificate"],
            g["write"]["cap"],
            strict=True,
        ):
            assert s == (a > 1 and b > 0.001)
        assert g["write"]["min_margin"] >= 0.25
        assert all(len(x) == 16 and set(x) <= {0, 1} for x in g["key"])
        assert all(
            t > 0 and math.isfinite(t) for r in g["clock"].values() for t in r.values()
        )
    return dict(
        sha256=sha256(Path("relation_large.json").read_bytes()).hexdigest(),
        dev=split(groups[:8]),
        test=split(groups[8:]),
        total_time={k: timer(groups, k) for k in ["cpu", "wall"]},
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
