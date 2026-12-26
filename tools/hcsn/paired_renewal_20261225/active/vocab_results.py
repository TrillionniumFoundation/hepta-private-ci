"""Audit identity, admission and scores at the unit of one counterfactual edit."""

import hashlib
import json
from pathlib import Path
from statistics import mean, median


def read(file):
    return json.loads(Path(file).read_text())


def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def verify_score(a, y=0):
    assert a["preserved"] == sum(a["keep"]) and len(a["keep"]) == a["old"]
    assert a["target"] == (a["margins"][0] > 0)
    assert a["prefix"] == sum(x > 0 for x in a["margins"][1:])
    assert a["kl"] >= -1e-9
    if "pair" in a:
        assert len(a["pair"]) == 13 and a["old"] == 10
        assert a["neighborhood_wins"] == sum(d < 0 for d in a["pair"][3:])
        assert all(
            m <= d + 1e-5 for m, d in zip(a["margins"], a["pair"][:3], strict=True)
        )


def numbers(records):
    result = dict(
        target=sum(a["target"] for a in records),
        prefix=sum(a["prefix"] for a in records),
        keep=sum(a["preserved"] for a in records),
        kl=mean(a["kl"] for a in records),
        all_keep=sum(a["preserved"] == a["old"] for a in records),
        both=sum(a["target"] and a["prefix"] == len(a["margins"]) - 1 for a in records),
        strict=sum(
            a["target"]
            and a["prefix"] == len(a["margins"]) - 1
            and a["preserved"] == a["old"]
            for a in records
        ),
    )
    if "pair" in records[0]:
        result.update(
            main_pair=sum(a["pair"][0] > 0 for a in records),
            para_pair=sum(sum(x > 0 for x in a["pair"][1:3]) for a in records),
            near_pair=sum(a["neighborhood_wins"] for a in records),
        )
    return result


def summarize(rows):
    source = [r["original"] for r in rows]
    for a in source:
        verify_score(a)
    out = dict(n=len(rows), original=numbers(source), methods={})
    for k in sorted(rows[0]["arms"]):
        t = [r["arms"][k] for r in rows]
        for a in t:
            verify_score(a["test"])
            verify_score(a["dev"])
            if a["accept"]:
                assert a["dev"]["target"] and a["dev"]["preserved"] >= 11
        raw = [a["test"] for a in t]
        gated = [
            a if r["accept"] else o for a, r, o in zip(raw, t, source, strict=True)
        ]
        d = dict(
            raw=numbers(raw),
            selected=numbers(gated),
            accepted=sum(a["accept"] for a in t),
        )
        if "build" in t[0]:
            d.update(
                cache_error=max(max(a["dev_error"], a["test_error"]) for a in t),
                backwards=sum(a["build"]["backward"] for a in t),
                mean_norm=mean(a["norm"] for a in t),
            )
            if k != "bp":
                d.update(
                    min_conservative=min(
                        a["build"]["conservative"] for a in t if a["patch"] is not None
                    ),
                    max_constraints=max(
                        a["build"]["cuts"] for a in t if a["patch"] is not None
                    ),
                )
        times = {}
        for unit in ["cpu", "wall"]:
            times[unit] = {}
            for name in t[0]["clock"]:
                if all(name in a["clock"] for a in t):
                    vals = [a["clock"][name][unit] for a in t]
                    times[unit][name] = dict(median=median(vals), sum=sum(vals))
            if "build" in t[0]["clock"]:
                vals = [
                    r["clock"]["extract"][unit]
                    + a["clock"]["build"][unit]
                    + a["clock"].get("dev_full", {}).get(unit, 0.0)
                    for r, a in zip(rows, t, strict=True)
                ]
                times[unit]["proposal_and_gate"] = dict(
                    median=median(vals), sum=sum(vals)
                )
        d["times"] = times
        out["methods"][k] = d
    return out


def external(stems, selection, panel, routed=None):
    batches = [read(s) for s in stems]
    meta = read(selection)
    ids = meta[panel]
    rows = [r for b in batches for r in b["rows"]]
    assert [r["id"] for r in rows] == [r["id"] for r in ids]
    assert len(set(r["id"] for r in rows)) == len(rows)
    for b in batches:
        assert b["selection"] == digest(selection) and b["data"] == meta.get(
            "sha", meta.get("data")
        )
        for key, sha in b["source"].items():
            assert sha == digest(key + ".py")
        for row in b["rows"]:
            assert set(row["arms"]) == set(b["arms"])
            assert row["calls"] == 2 + 2 * sum(
                a["patch"] is not None for a in row["arms"].values()
            )
    result = summarize(rows)
    result.update(
        calls=sum(r["calls"] for r in rows),
        old_top=sum(r["old"] == r["top"] for r in ids),
    )
    if routed:
        r = read(routed)
        assert r["selection"] == digest(selection) and r["source"] == digest(
            "subject_gate.py"
        )
        joined = []
        for v, u in zip(r["rows"], rows, strict=True):
            assert v["id"] == u["id"]
            for k, a in v["arms"].items():
                assert a["patch"] == u["arms"][k]["patch"]
                assert a["token_pair_error"] < 1e-4
            joined.append(dict(**v, original=u["original"]))
        d = summarize(joined)
        for key in ["exact", "literal"]:
            patterns = [r["test_gate"][key] for r in joined]
            d[key] = [
                sum(x[0] for x in patterns),
                sum(sum(x[1:3]) for x in patterns),
                sum(sum(x[3:]) for x in patterns),
            ]
        d.update(
            geometry=r["geometry"],
            frames=sum(
                r[p]["frames"] for r in joined for p in ["test_gate", "dev_gate"]
            ),
            gate_error=max(
                r[p]["error"] for r in joined for p in ["test_gate", "dev_gate"]
            ),
            token_pair_error=max(
                a["token_pair_error"] for r in joined for a in r["arms"].values()
            ),
        )
        result.update(routed=d)
    return result


def fixtures():
    out = {}
    for name in ["vocab_trial", "cone_trial"]:
        v = read(name + ".json")
        assert v["source"] == digest("vocab_experiment.py") and len(v["rows"]) == 6
        assert v["calls"] == sum(r["full_calls"] for r in v["rows"])
        for r in v["rows"]:
            for k, a in r["arms"].items():
                if name == "cone_trial":
                    assert (
                        min(a["dev"]["margins"]) >= 0.25
                        and a["meta"]["cone"]["feasible"]
                    )
                assert max(a[q]["max_cache_error"] for q in ["dev", "test"]) < 1e-4
        out[name] = summarize(v["rows"])
    return out


if __name__ == "__main__":
    out = fixtures()
    out["counterfact"] = external(
        ["external_00_31.json", "external_32_63.json"], "external_ids.json", "items"
    )
    for tag in ["known", "fresh"]:
        if Path(tag + "_routed.json").exists():
            files = (
                ["known_raw.json"]
                if tag == "known"
                else ["fresh_00_31.json", "fresh_32_63.json"]
            )
            out[tag] = external(files, "known_cases.json", tag, tag + "_routed.json")
    print(json.dumps(out, indent=1, allow_nan=False))
