"""Cross-author paired summaries, activation/rollback and sequential regret audit."""

import json
from pathlib import Path
from statistics import fmean, median

NETWORK = [
    "hybrid",
    "cross",
    "sigcross",
    "sighybrid",
    "young",
    "gru",
    "attention",
    "recency",
    "local",
    "two",
    "four",
    "small",
]
UPDATE = ["head", "full"]
ADDITIONAL = ["expert", "half", "window", "whole"]
ALL = NETWORK + UPDATE + ADDITIONAL


def result(r, k, source=False):
    if k in NETWORK:
        if source:
            raise ValueError("not an edit")
        return r["frozen"][k]
    group = r["updates"]
    phase = "old" if source else "test"
    return group[k][phase] if k in UPDATE else group["direct"][phase][k]


def audit(d):
    records = d["records"]
    assert len(records) == len(set(x["book"] for x in records)) == 18
    for x in records:
        assert x["book"].split("-")[0] == x["author"]
        for key in (False, True):
            for k in UPDATE + ADDITIONAL if key else ALL:
                p = result(x, k, key)
                assert (
                    0 < p["correct"] < p["n"] == (32768 if key else 16384)
                    and 0 < p["bpb"] < 30
                )
                if k in ["window", "whole"]:
                    assert (
                        p["error"] < 1.0e-7 and -1.0e-7 < p["regret_bits"] <= 1.58496251
                    )
                    assert p["blocks"] == (p["n"] // 64 if k == "window" else 1)
        assert (
            x["updates"]["head"]["updated"] == 12416
            and x["updates"]["full"]["updated"] == 25568
        )
        for name in ["head", "full", "direct"]:
            assert min(x["updates"][name]["fit"]) > 0
        assert x["updates"]["direct"]["restored_max"] == 0
    assert d["seed"] == 1459
    return dict(
        reference=d["source"]["bpb"],
        unique=len(set(x["author"] for x in records)),
        max_error=max(
            result(x, k, s)["error"]
            for x in records
            for k in ("window", "whole")
            for s in (True, False)
        ),
        books={r["book"]: r["overlap"] for r in records},
        converted=sum(r["edits"] for r in records),
        sizes=[
            min(r["updates"]["direct"]["bytes"] for r in records),
            max(r["updates"]["direct"]["bytes"] for r in records),
        ],
    )


def summarize(records, source):
    authors = sorted({q["author"] for q in records})

    def groups(fn):
        return [fmean(fn(q) for q in records if q["author"] == a) for a in authors]

    def mean(fn):
        return fmean(groups(fn))

    def test(k):
        return groups(lambda r: result(r, k)["bpb"])

    def differences(k, b):
        a = [v - w for v, w in zip(test(k), test(b), strict=True)]
        return dict(
            avg=fmean(a),
            median=median(a),
            wins=sum(t < 0 for t in a),
            worst=max(a),
            per_group=a,
        )

    def time(r, k, i):
        if k == "expert":
            return result(r, "expert")["infer"][i]
        if k in ("window", "whole", "half"):
            return (
                result(r, "hybrid")["infer"][i]
                + result(r, "expert")["infer"][i]
                + result(r, k)["extra"][i]
            )
        return result(r, k)["infer"][i]

    m = {}
    for k in ALL:
        item = dict(
            bpb=fmean(test(k)),
            accuracy=mean(lambda r: result(r, k)["correct"] / 16384),
            infer=[mean(lambda r: time(r, k, i)) for i in range(2)],
        )
        if k not in NETWORK:
            old = groups(lambda r: result(r, k, True)["bpb"] - source)
            key = k if k in UPDATE else "direct"
            item.update(
                old_delta=fmean(old),
                old_worst=max(old),
                fit=[mean(lambda r: r["updates"][key]["fit"][i]) for i in range(2)],
                old_better=sum(t < 0 for t in old),
            )
        m[k] = item
    pairs = [
        ("hybrid", k)
        for k in (
            "cross",
            "sighybrid",
            "young",
            "gru",
            "attention",
            "recency",
            "local",
            "small",
        )
    ]
    pairs += [(k, "hybrid") for k in UPDATE + ADDITIONAL] + [
        (a, b)
        for a in ["window", "whole", "half"]
        for b in ["head", "full", "expert", "small"]
    ]
    return dict(
        n=len(records),
        groups=authors,
        overlap=[sum(r["overlap"][i] for r in records) for i in (0, 1)],
        predictions=m,
        contrasts={a + "-" + b: differences(a, b) for a, b in pairs},
    )


def run():
    x = json.loads(Path("book_transfer.json").read_text())
    d = audit(x)
    for group, select in [("outside", False), ("inside", True)]:
        d[group] = summarize(
            [r for r in x["records"] if (r["author"] == "shakespeare") == select],
            d["reference"],
        )
    return d


if __name__ == "__main__":
    Path("book_results.json").write_text(
        json.dumps(run(), indent=1, allow_nan=False) + "\n"
    )
