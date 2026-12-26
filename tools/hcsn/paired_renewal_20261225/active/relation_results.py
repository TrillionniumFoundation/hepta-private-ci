"""Audit all scored switches from the packed masks and physical model outputs."""

from pathlib import Path
from statistics import median
import json
import hashlib


def read(p):
    return json.loads(Path(p).read_text())


def check(p):
    for name, d in p.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != d:
            raise ValueError(name)


def decode(hexadecimal):
    raw = bytes.fromhex(hexadecimal)
    assert len(raw) == 192 * 2
    return [
        [bool(raw[2 * i + j // 8] & (1 << (j % 8))) for j in range(16)]
        for i in range(192)
    ]


def remeasure(ar, phys, selection):
    tr = decode(ar["triggers"])
    items = []
    for ix, (row, (ident, other, target, old), gate) in enumerate(
        zip(phys, selection, tr, strict=True)
    ):
        assert (
            row["id"] == ident
            and row["other"] == other
            and row["ok"]
            and row["min_certificate"] > 0
            and row["min_margin"] >= 0.25
        )
        base = row["original"]
        edited = [target if b else t for t, b in zip(base, gate, strict=True)]
        items.append(
            dict(
                known=base[0] == old,
                main=edited[0] == target,
                para=edited[1:3].count(target),
                near=sum(a == b for a, b in zip(edited[3:13], base[3:13], strict=True)),
                other=sum(a == b for a, b in zip(edited[13:], base[13:], strict=True)),
                attempted_near=sum(gate[3:13]),
                attempted_other=sum(gate[13:]),
                both=edited[:3] == [target] * 3 and edited[3:] == base[3:],
                base_para=base[1:3].count(target),
            )
        )
    for name, rows in [("dev", items[:64]), ("test", items[64:])]:
        assert len(rows) == ar[name]["n"]
        for k in rows[0]:
            if sum(r[k] for r in rows) != ar[name][k]:
                raise ArithmeticError((name, k))
    return [x["both"] for x in items[64:]]


def paired(p, mode):
    times = p["splits"][mode]
    assert len(times) == 9
    assert all(sorted(t["order"]) == ["adam", "ce", "ridge"] for t in times)
    res = {}
    for tag in ["cpu", "wall"]:
        setup = p["setup"][mode + "_train_only"][tag]
        c = [t["clocks"] for t in times]

        def dist(vals):
            return [min(vals), median(vals), max(vals)]

        res[tag] = dict(
            train_features=setup,
            solvers={k: dist([r[k][tag] for r in c]) for k in ["ridge", "adam", "ce"]},
            fit_ratio=dist([r["adam"][tag] / r["ridge"][tag] for r in c]),
            paired_ratio=dist(
                [(setup + r["adam"][tag]) / (setup + r["ridge"][tag]) for r in c]
            ),
        )
    return res


def run():
    meta = read("relation_ids.json")
    phys = read("relation_physical.json")
    p = read("relation_paired.json")
    m = read("relation_fit.json")
    check(phys["sources"])
    check(m["source"])
    check(p["source"])
    assert 0 <= m["pricing"]["max_error"] < 1e-10
    ids = meta["dev"] + meta["test"]
    assert len(ids) == len(phys["rows"]) == 192
    report = dict(
        min_gap=min(r["min_margin"] for r in phys["rows"]),
        min_certificate=min(r["min_certificate"] for r in phys["rows"]),
        modes={},
    )
    for mode, t in m["modes"].items():
        winners = {k: remeasure(v, phys["rows"], ids) for k, v in t["arms"].items()}
        a = winners["directed_ridge"]
        disagreements = {}
        for k, b in winners.items():
            disagreements[k] = [
                sum(x and not y for x, y in zip(a, b, strict=True)),
                sum(y and not x for x, y in zip(a, b, strict=True)),
            ]
        report["modes"][mode] = dict(
            paired=paired(p, mode),
            ridge_vs=disagreements,
            head={
                k: [v["dev"]["both"], v["test"]["both"]] for k, v in t["arms"].items()
            },
        )
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
