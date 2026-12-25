"""Validate all registration comparisons, timing, retention and paired time-to-quality."""

import json
from pathlib import Path
from statistics import fmean, median

from acoustic_model import ARMS
from speaker_edits import MODES, SEEDS, SHOTS


def read(name):
    return json.loads(Path(name + ".json").read_text())


def registration(data):
    assert data["modes"] == MODES
    speakers = data["speakers"]
    keys = [z["speaker"] for z in speakers]
    assert keys == ([4, 5] if data["official"] else [11])
    for z in speakers:
        assert {(r["seed"], r["shots"]) for r in z["records"]} == {
            (s, k) for s in SEEDS for k in SHOTS
        }
        assert len(z["records"]) == 9
        for r in z["records"]:
            assert z["n"] == r["n"] + 20 * r["shots"]
            assert all(
                len(v) == 7 and min(v) >= 0 and max(v) <= r["n"]
                for v in r["hits"].values()
            )
    out = {}
    for arm in ARMS:
        item = {}
        for m in ["correct", "batch"]:
            nums = [s["methods"][arm][m] for s in speakers]
            item[m] = {
                "n": sum(s["n"] for s in speakers),
                "hits": nums,
                "rate": sum(nums) / sum(s["n"] for s in speakers),
            }
        for k in SHOTS:
            q = [row for z in speakers for row in z["records"] if row["shots"] == k]
            denom = sum(r["n"] for r in q)
            d = [r["diagnostics"][arm] for r in q]
            item[str(k)] = {
                "n_per_seed": denom // len(SEEDS),
                "max_dual_error": max(r["dual"] for r in d),
                "changed": sum(r["changed"] for r in d),
                "accuracy": {
                    m: sum(r["hits"][arm][i] for r in q) / denom
                    for i, m in enumerate(MODES)
                },
            }
        out[arm] = item
    return out


def group(info, keys, shots):
    entries = [
        (r, s)
        for k in keys
        for s in [info[str(k)]]
        for r in s["records"]
        if r["shots"] == shots
    ]
    assert len(entries) == 3 * len(keys)
    methods = entries[0][0]["methods"].keys()
    results = {}
    for name in methods:
        rows = [(row["methods"][name], row, s) for row, s in entries]
        q = sum(t[1]["queries"] for t in rows)
        o = sum(t[2]["other_n"] for t in rows)
        assert q == 3 * ((1840 - 40 * shots) if len(keys) > 1 else (998 - 20 * shots))
        solve = [m["seconds"] for m, r, s in rows]
        total = [m["seconds"] + r["support_encoder"] + r["prepare"] for m, r, s in rows]
        results[name] = dict(
            query=sum(t[0]["query"] for t in rows) / q,
            other=sum(t[0]["other"] for t in rows) / o,
            worst_other=min(
                (m["other"] - s["original"]) / s["other_n"] for m, r, s in rows
            ),
            old_center=sum(t[0]["old_center"] for t in rows) / o,
            support=fmean(m["support"] / (shots * 20) for m, r, s in rows),
            solve_ms=1000 * median(solve),
            with_features_ms=1000 * median(total),
            per_speaker={
                str(k): sum(
                    r["methods"][name]["query"] for r, s in entries if s["held"] == k
                )
                / sum(r["queries"] for r, s in entries if s["held"] == k)
                for k in keys
            },
        )
        if name in ["unchanged", "center"]:
            results[name].pop("with_features_ms")
    step_names = ["step1", "step4", "step16", "step64"]
    paired = []
    for r, s in entries:
        d = r["methods"]
        base = d["edit"]
        assert d["unchanged"]["other"] == s["original"]
        assert base["objective"] <= min(d[n]["objective"] for n in step_names) + 1.0e-4
        v = r["algebra"]
        assert v["residual"] < 1.0e-4 and all(
            a <= b + 5.0e-5 for a, b in v["steps"].values()
        )
        assert all(
            d[n]["seconds"] < d[m]["seconds"]
            for n, m in zip(step_names[:-1], step_names[1:], strict=True)
        )
        first = next((n for n in step_names if d[n]["query"] >= base["query"]), None)
        pre = r["support_encoder"] + r["prepare"]
        paired.append(
            {
                "speaker": s["held"],
                "seed": r["seed"],
                "first": first,
                "ratio": None
                if first is None
                else (pre + d[first]["seconds"]) / (pre + base["seconds"]),
            }
        )
    viable = [r["ratio"] for r in paired if r["ratio"] is not None]
    agg = next(
        (n for n in step_names if results[n]["query"] >= results["edit"]["query"]), None
    )
    return {
        "methods": results,
        "paired": paired,
        "reached": len(viable),
        "paired_median": median(viable) if viable else None,
        "aggregate": agg,
    }


def run():
    out = {}
    traces = read("match_speaker")
    for label, keys in [("development", [11]), ("official", [4, 5])]:
        measured = read("enroll_" + label)
        results = registration(measured)
        comparisons = {}
        for arm, z in traces["replicas"].items():
            comparisons[arm] = {}
            for shots in SHOTS:
                summary = group(z["panels"], keys, shots)
                reference = results[arm][str(shots)]["accuracy"]
                for tag, r in [
                    ("edit", "edit"),
                    ("center", "offset"),
                    ("unchanged", "frozen"),
                ]:
                    assert summary["methods"][tag]["query"] == reference[r]
                comparisons[arm][str(shots)] = summary
        out[label] = dict(registration=results, comparison=comparisons)
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
