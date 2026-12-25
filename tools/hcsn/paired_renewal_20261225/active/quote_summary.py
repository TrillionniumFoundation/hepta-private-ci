"""Rebuild the paid comparison and physical-packet checks for both repricing models."""

from pathlib import Path
from statistics import median, mean
import hashlib, json
import numpy as np
from summarize import intervals


def run():
    def read(n):
        return json.loads(Path(n + ".json").read_text())

    raw = read("quote_labels")
    native = read("quote_replay")
    assert len(raw["results"]) == 12 and len(native["records"]) == 4
    out = {}
    for mode in ["output", "feedback"]:
        cmp = {}
        stats = {}
        for alg in ["write", "bp"]:
            rows = [
                r
                for r in raw["results"]
                if r["model"] == mode and r["algorithm"] == alg
            ]
            assert [r["seed"] for r in rows] == [113, 227, 349]
            for r in rows:
                assert (
                    r["correct"] == sum(h for p, h, n in r["subjects"])
                    and len(r["subjects"]) == 9
                    and sum(n for p, h, n in r["subjects"]) == 2947
                )
                assert r["validation"] == max(h for h, t in r["history"])
            cmp[alg] = np.mean([[h / n for p, h, n in r["subjects"]] for r in rows], 0)
            a = stats[alg] = dict(
                test=mean(r["correct"] for r in rows) / 2947,
                validation=mean(r["validation"] for r in rows),
                wall=median(r["wall"] for r in rows),
                process=median(r["process"] for r in rows),
            )
            for g in [0.85, 0.9]:
                times = [
                    r["wall"]
                    if alg == "write"
                    else next(t for h, t in r["history"] if h >= g)
                    for r in rows
                    if r["validation"] >= g
                ]
                a[str(g)] = [len(times), median(times) if times else None]
            if alg == "write":
                assert len(set(r["pred"] for r in rows)) == 1
        for method in ["transfer", "write"]:
            r = next(
                k
                for k in native["records"]
                if k["model"] == mode and k["method"] == method
            )
            rows = (
                raw["transfer"]
                if method == "transfer"
                else [k for k in raw["results"] if k["algorithm"] == "write"]
            )
            row = next(k for k in rows if k["model"] == mode)
            assert (
                r["hia"]["changed"] == 0
                and r["training"]["changed"] == 0
                and r["hia"]["correct"] == r["exact_correct"] == row["correct"]
            )
            assert (
                r["output_class_digest"]
                == hashlib.sha256(bytes(map(int, row["pred"]))).hexdigest()
            )
            assert (
                r["words"] == 2070 * 2947
                and r["quotes"] == 768 * 2947
                and r["hia"]["all_with_global_gap"] == 2947
            )
            if method == "transfer":
                stats["transfer"] = row["correct"] / 2947
        stats["paired"] = intervals(cmp["write"], cmp["bp"])
        out[mode] = stats
    out.update(
        words=sum(t["words"] for t in native["records"]),
        quotes=sum(t["quotes"] for t in native["records"]),
        max_boundary_error=max(
            j["barrier_max"] for t in native["records"] for j in t["activation_error"]
        ),
        max_logit=max(r["hia"]["max_logit_error"] for r in native["records"]),
        max_fast=max(r["training"]["max_logit_error"] for r in native["records"]),
        table=raw["table_time"],
    )
    return out


if __name__ == "__main__":
    result = json.dumps(run(), allow_nan=False, indent=2)
    Path("quote_summary.json").write_text(result + "\n")
    print(result)
