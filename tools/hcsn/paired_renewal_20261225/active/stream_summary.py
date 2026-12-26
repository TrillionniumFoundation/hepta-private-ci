"""Check aggregate accuracy and each individual speaker, including the first four positions."""

from statistics import median
import json
from relation_results import check, read


def group(items, idx):
    def ratio(rows, key, denom):
        d = sum(v[denom] for v in rows)
        return None if not d else 100 * sum(v[key][idx] for v in rows) / d

    def acc(rows):
        early = ratio(rows, "beg", "early")
        n = sum(v["n"] - v["early"] for v in rows)
        later = (
            None
            if n == 0
            else 100 * sum(v["hits"][idx] - v["beg"][idx] for v in rows) / n
        )
        return [
            ratio(rows, "hits", "n"),
            early,
            later,
            sum(v["amplitude"][idx] * v["n"] for v in rows) / sum(v["n"] for v in rows),
        ]

    def loss(rows):
        change = [100 * (v["hits"][idx] - v["hits"][0]) / v["n"] for v in rows]
        return [sum(x < 0 for x in change), min(change)]

    old = []
    extra = []
    target = []
    official = []
    dev = []
    for case, rows in items:
        key = case["speaker"]
        target.append(rows[str(key)])
        for p, v in rows.items():
            if int(p) == key:
                continue
            (old if (int(p) == 11) != (key == 11) else extra).append(v)
    for shot in (1, 3, 5):
        for out, development in [(official, False), (dev, True)]:
            part = [
                v
                for (r, _), v in zip(items, target, strict=True)
                if (r["speaker"] == 11) == development and r["shots"] == shot
            ]
            out.append(ratio(part, "hits", "n"))
    assert len(old) == 36 and len(extra) == 18
    return dict(
        official=official,
        dev=dev,
        old=loss(old),
        extra=loss(extra),
        target=acc(target),
        retention=acc(old + extra),
    )


def run():
    d = read("stream_gate.json")
    check(d["sources"])
    base = read("price_write.json")
    assert (
        d["previous"] == base["setup"]["sha"]
        and d["old_indices"] == base["setup"]["old"]
    )
    assert d["physical16"] == base["setup"]["transmission"]["physical16"]["words"]
    rows = d["records"]
    assert len(rows) == 27 and len(d["arms"]) == len(set(d["arms"])) == 50
    for t, p in zip(rows, base["records"], strict=True):
        assert [t[k] for k in ("speaker", "seed", "shots", "support")] == [
            p[k] for k in ("k", "seed", "shots", "support")
        ]
        assert t["drift"] < 1e-10 and t["gap"] < 1e-7
        for name, v in t["blocks"].items():
            q = v["scores"]
            assert set(q) == {"11", "4", "5"}
            for s, a in q.items():
                b = t["blocks"]["32"]["scores"][s]
                assert a["n"] == b["n"] and 0 <= a["early"] <= a["n"]
                assert a["hits"][:2] == b["hits"][:2] and len(a["hits"]) == 50
                assert all(
                    0 <= x <= a["early"] and 0 <= z - x <= a["n"] - a["early"]
                    for x, z in zip(a["beg"], a["hits"], strict=True)
                )
                assert all(0 <= x <= 1 for x in a["amplitude"])
            active = str(t["speaker"])
            prior = p["trials"]["160"]["physical16_safe"]
            assert q[active]["hits"][:2] == [p["query"], prior["query"]]
            for i, expect in enumerate([p["older"], prior["older"]]):
                assert (
                    sum(
                        a["hits"][i]
                        for s, a in q.items()
                        if (s == "11") != (active == "11")
                    )
                    == expect
                )
    scores = {}
    for block in ("1", "32", "128"):
        items = [(r, r["blocks"][block]["scores"]) for r in rows]
        arms = {key: group(items, i) for i, key in enumerate(d["arms"])}
        for a in arms.values():
            gains = [
                x - y
                for x, y in zip(a["official"], arms["base"]["official"], strict=True)
            ]
            a["pass"] = min(gains) >= 5 and a["old"][0] + a["extra"][0] == 0
        scores[block] = arms
    times = {
        k: {f: median(r["clock"][k][f] for r in rows) for f in ("wall", "cpu")}
        for k in rows[0]["clock"]
    }
    return dict(
        peer_keys=["official", "dev"],
        accuracy=["pooled", "early", "later", "mean_amp"],
        variation=["drops", "worst_pp"],
        median=times,
        main="mixed_8_option",
        max_anchor=max(r["drift"] for r in rows),
        max_replay=max(r["blocks"]["32"]["replay"] for r in rows),
        negative_scale=sum(q[2] <= 0 for r in rows for q in r["profiles"]),
        results=scores,
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
