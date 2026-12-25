"""Work- and author-balanced contrasts, consistency with the first edit and native estimator."""

from pathlib import Path
from statistics import median, fmean
import math, json
import numpy as np

NAMES = ["hybrid", "cross", "gru", "recency", "local", "two", "four", "small"]
MODES = ["fixed", "half", "window", "whole"]


def table(recs, original):
    groups = sorted({q["author"] for q in recs})

    def values(k, name, method, i):
        return np.array(
            [
                fmean(q[k][name][method][i] for q in recs if q["author"] == h)
                for h in groups
            ]
        )

    out = dict(groups=groups, rows={})
    for name in NAMES:
        profile = {}
        for method in MODES:
            v = values("tail", name, method, 0)
            diff = values("tail", "hybrid", method, 0) - v
            old = values("old", name, method, 0) - original[name]
            worst = max(q["old"][name][method][0] - original[name] for q in recs)
            if method in ["window", "whole"]:
                assert (
                    worst
                    <= math.log2(3) / (64 if method == "window" else 32768) + 1e-10
                )
            profile[method] = dict(
                query=float(values("query", name, method, 0).mean()),
                old=float(old.mean()),
                old_worst=worst,
                tail=float(v.mean()),
                accuracy=float(values("tail", name, method, 1).mean() / 4096),
                hybrid_delta=float(diff.mean()),
                hybrid_worst=float(diff.max()),
                hybrid_wins=int((diff < 0).sum()),
                per_group=diff.tolist(),
            )
        out["rows"][name] = profile
    return out


def run():
    records = json.loads(Path("expert_bases.json").read_text())
    native = json.loads(Path("native_edit.json").read_text())
    book = json.loads(Path("book_transfer.json").read_text())
    base = {r["book"]: r for r in book["records"]}
    nat = {r["tag"]: r for r in native["records"]}
    assert len(nat) == len(records["records"]) == len(base) == 18
    for q in records["records"]:
        row = nat[q["book"]]
        assert q["gap"] >= 0
        d = base[q["book"]]["updates"]["direct"]
        assert (
            row["table"] == d["sha256"]
            and abs(row["reference"] - d["test"]["expert"]["bpb"]) < 1.0e-9
        )
        assert abs(row["mixed_ref"] - d["test"]["half"]["bpb"]) < 1.0e-9
        for k in ["whole", "window", "half"]:
            assert q["query"]["hybrid"][k][1] == d["test"][k]["correct"]
    out = {
        tag: table(
            [r for r in records["records"] if (r["author"] == "shakespeare") == flag],
            records["original"],
        )
        for tag, flag in [("inside", True), ("outside", False)]
    }
    out["min_gap"] = min(q["gap"] for q in records["records"])
    rows = list(nat.values())
    full = rows + native["examples"]
    assert native["rejections"] == 6 and len(full) == 23
    assert all(
        [r["unigrams"], r["pairs"], r["triples"]] == [16384, 16384, 16383] for r in full
    )
    out["native"] = dict(
        items=sum(q["items"] for q in rows),
        fingerprints_equal=sum(q["table"] == q["native"] for q in rows),
        max_bias=max(q["max_bias"] for q in full),
        min_separation=min(q["closest_bucket_gap"] for q in full),
        probability=max(q["max_log"] for q in rows),
        mixed=max(q["max_mix"] for q in rows),
        bpb=max(abs(q["bpb"] - q["reference"]) for q in rows),
        mixed_bpb=max(abs(q["mixed"] - q["mixed_ref"]) for q in rows),
        first_ns=median(q["trial_ns"][0] for q in rows),
        repeat_ns=median(t for q in rows for t in q["trial_ns"][1:]),
        host_ns=median(q["repack_ns"] for q in rows),
        expert_changes=sum(q["changed"] for q in rows),
        mixed_changes=sum(q["changed_mix"] for q in rows),
    )
    return out


if __name__ == "__main__":
    data = run()
    Path("expert_summary.json").write_text(
        json.dumps(data, allow_nan=False, indent=1) + "\n"
    )
