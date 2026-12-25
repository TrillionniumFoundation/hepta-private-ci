"""Validate correctness bitmaps against individual speakers and summarize the two clocks."""

import json
from pathlib import Path
from statistics import median, mean
import numpy as np


def bits(s, n=2264):
    b = np.unpackbits(np.frombuffer(bytes.fromhex(s), dtype=np.uint8))
    if len(b) != n:
        raise ValueError("size")
    return b.astype(bool)


def summary(raw, original):
    ids = [bits(original["speaker" + str(k)]) for k in [4, 5]]
    who = ids[0] | ids[1]
    assert who.sum() == 1840
    records = raw["records"]
    assert len(records) == 30
    d = {}
    for a in sorted({r["arm"] for r in records}):
        rows = [r for r in records if r["arm"] == a]
        assert [r["seed"] for r in rows] == [113, 227, 349]
        for r in rows:
            z = bits(r["decisions"])
            assert [int(z[m].sum()) for m in ids] == [r["four"], r["five"]]
            assert int(z.sum()) == r["official"] and int(z[who].sum()) == r["new"]
            assert int(bits(r["shuffled_decisions"])[who].sum()) == r["shuffled"]
            assert r["valid"] == max(x[0] for x in r["history"])
            if a in ("group", "independent"):
                assert len(set(r["selected"])) == 60
        rec = d[a] = {
            key: mean(r[key] for r in rows) / n
            for key, n in zip(
                ["valid", "new", "four", "five", "official", "shuffled"],
                [998, 1840, 900, 940, 2264, 1840],
                strict=True,
            )
        }
        bp = a in ("bp", "attention", "lif")
        if not bp:
            assert len({r["decisions"] for r in rows}) == 1
        rec.update(
            parameters=rows[0]["parameters"],
            wall=median(r["wall"] for r in rows),
            process=median(r["process"] for r in rows),
        )
        for threshold in (0.7, 0.8):
            times = [
                next(t for h, t in r["history"] if h / 998 >= threshold)
                if bp
                else r["wall"]
                for r in rows
                if r["valid"] / 998 >= threshold
            ]
            rec[str(threshold)] = [len(times), median(times) if times else None]
        ref = "pair" if a == "time" else a
        old = [x for x in original["records"] if x["arm"] == ref]
        if old:
            rec["delta_vs_plain_new"] = rec["new"] - mean(r["new"] for r in old) / 1840
    assert len(d) == 10
    return d


if __name__ == "__main__":

    def read(key):
        return json.loads(Path(key + ".json").read_text())

    out = {
        k: summary(read("shd_" + k), read("../" + old))
        for k, old in [("mass", "hearing_mass"), ("bins", "hearing")]
    }
    search = read("hear_search")
    for name, r in out["mass"].items():
        a = out["bins"][name]
        print(
            name,
            *[
                round(100 * x, 2)
                for x in [
                    r["valid"],
                    r["new"],
                    r["four"],
                    r["five"],
                    r["official"],
                    r["shuffled"],
                    a["valid"],
                    a["new"],
                    a["four"],
                    a["five"],
                ]
            ],
            round(r["wall"], 2),
            round(a["wall"], 2),
        )
    out.update(
        search_wall=sum(row["seconds"] for row in search["rows"]),
        development_extra=sum(r["seconds"] for r in read("block_dev").values()),
        preparation=sum(search["prep"].values()),
    )
    Path("shd_summary.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
