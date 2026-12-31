"""Offline summary and integrity checks. Only Python's standard library is needed."""
from pathlib import Path
import statistics
import json
import hashlib
import sys

D = Path(__file__).resolve().parent
OLD = D.parent / "joint_belief_hia"


def check(x, why="mismatch"):
    if not x:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(name):
    return json.loads((D / (name+".json")).read_bytes())


def semantic():
    old = json.loads((OLD/"RESULTS.json").read_bytes())
    eq, plans, fused = map(read, ("EQUIV", "PLANS", "FUSED"))
    check(plans["equivalence"] == sha((D/"EQUIV.json").read_bytes()))
    check(eq["physical"] == plans["physical"] == old["payload"])
    check(eq["receipts"]["hia"]["source"] == sha((D/"fast28.hia").read_bytes()))
    check(eq["receipts"]["original"] == old["compiled"]["28"])
    check(eq["receipts"]["checked"]["ir"] == eq["receipts"]["hia"]["ir"])
    check(sha((OLD/"bank28.hia").read_bytes()) == old["compiled"]["28"]["source"])
    check(eq["signed_zero_control"]["word_diff"] == 104 and eq["signed_zero_control"]["numeric_diff"] == 0)
    check(eq["rejected"] == 17 and plans["scope_rejections"] == 8 and fused["rejected"] == 18)
    check(all(len(s["rows"]) == 6 for s in (eq, plans, fused, old)))
    for name, r in plans["receipts"].items():
        if name != "bounded":
            check(r["ir"] == eq["receipts"]["hia"]["ir"])
    for k in ("still", "moving"):
        check(plans["receipts"]["scheduled"]["frames"][k] < plans["receipts"]["cmov"]["frames"][k])
    for a, b, c, d in zip(eq["rows"], plans["rows"], fused["rows"], old["rows"]):
        check(a["rows"] == b["n"] == c["n"] == d["rows"] == 16384)
        check(a["symbols"] == c["symbols"] == d["symbols"])
        check(a["all_words"] == b["all_words"])
        check(a["protected"] == b["scores"] == c["scores"] == d["cases"]["28"]["protected_score"])
        check(a["terminal"] == d["cases"]["28"]["integer"] and a["state"] == d["state"])
        check(a["features"] == d["features"] and a["f64"] == d["reference"])
        check(a["f64_sign_diff"] == b["disagreements"] == c["mismatches"] == a["mismatched_rows"] == 0)
        check(a["boundary_checks"] == 5 and c["forced_per_backend"] == 7)
        check(a["redirects"] == d["cases"]["28"]["redirect"] == 0)
    # The comparison and the lookup are constant on every 2^58-wide interval.
    q = 1 << 48
    for i in range(64):
        for raw in (i << 58, ((i+1) << 58)-1):
            expected = 9+sum(raw >= (q << j) for j in range(10, 15))
            check(expected == min(14, 9+i.bit_length()))
            check(((raw >> 55) & 504) == 8*i)
            check((((raw // 2) >> 54) & 504) == 8*i)
    return dict(rows=sum(r["rows"] for r in eq["rows"]), f64_max=max(r["f64_max_abs"] for r in eq["rows"]),
                f64_score_diff=sum(r["f64_score_diff"] for r in eq["rows"]))


def timing(label):
    result = read(label)
    trials = result["records"]
    check(len(trials) == (6 if "REPEAT" in label else 21))
    check([t["panel"] for t in trials[:6]] == list(range(6)))
    check(all(t["n"] == 1024 for t in trials[:6]))
    check(result["before"]["self_threads"] == 1)
    for t in trials:
        check(t["after"]["self_threads"] == 1)
        check(set(t["inner"]) == set(t["wall_ns"]) == set(t["cpu_ns"]))
        for k, loops in t["inner"].items():
            check(0 < loops <= 128)
            for source, median in (("wall_ns","median_us"), ("cpu_ns","thread_us")):
                v = t[source][k]
                check(len(v) == (3 if t["n"] >= 4096 else 7) and min(v) > 0)
                check(round(statistics.median(v)/t["n"]/loops/1e3,5) == t[median][k])
    def mean(metric):
        return {k:round(sum(t[metric][k] for t in trials[:6])/6,5) for k in trials[0][metric]}
    wall, thread = mean("median_us"), mean("thread_us")
    check(wall == result["mean_six_us"])
    return dict(wall=wall, thread=thread, start=result["before"]["utc"], end=result["after"]["utc"],
                other_four_threads=[result[k]["python_4_threads"] for k in ("before","after")],
                peak=result["after"]["peak_kib"], cpu=result["pinned"]["cpu"])


def main():
    paths = ["TIMES", "PLAN_TIMES", "REPEAT", "PLAN_REPEAT"]
    out = dict(semantics=semantic(), timing={k:timing(k) for k in paths})
    rows = read("TIMES")["records"]
    for label in paths[1:]:
        for a,b in zip(rows,read(label)["records"]):
            for field in ("panel", "n", "steps", "symbols", "scores", "exact"):
                check(a[field] == b[field], label+" "+field)
    cold = read("COLD")
    hashes = set()
    for key, records in cold["ns"].items():
        check(len(records) == 3)
        for row in records:
            hashes.add(row["score"])
        for term, measured in cold["median_ns"][key].items():
            check(statistics.median(row[term] for row in records) == measured)
    check(len(hashes) == 1)
    out["cold_ms"] = {k:{p:round(n/1e6, 3) for p,n in v.items()} for k,v in cold["median_ns"].items()}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
