"""Project only elapsed time, process CPU and call counts from the original cost ledger."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

PIN = "8392a0241d19d6b36bf0e891e95445fff9d3d7d6f1e119ae8c9e442b51ddffe3"


def breakdown(rows):
    result = {}
    for prefix in ("a2", "a4", "other"):
        group = [r for r in rows if (
            r["phase_id"].split(".")[0] if r["stage"] == "train" else "other") == prefix]
        times = [r["finished_ns"]-r["started_ns"] for r in group]
        cpu = [r["cpu_ns"] for r in group]
        if not times or not all(type(v) is int and v >= 0 for v in times + cpu):
            raise ValueError("missing time")
        result[prefix] = {
            "rows": len(group), "ns": sum(times), "cpu_ns": sum(cpu),
            "median_ns": median(times), "max_ns": max(times),
            "reader": sum(r["counts"]["reader_calls"]["exact"] for r in group),
            "native": sum(r["counts"]["native_calls"]["exact"] for r in group)}
    return result


def compute(raw):
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("other ledger")
    records = json.loads(raw)
    if len(records)!=8052 or Counter(r["status"] for r in records)!={"COMPLETE":8043,"FAILED":9}:
        raise ValueError("different phase population")
    comparison = {}
    for seed in range(20261223101,20261223105):
        rows = [r for r in records if r["unit"] == f"last_row:{seed}"]
        if len(rows)!=(224 if seed==20261223104 else 284):
            raise ValueError("incomplete ledger")
        for row in rows:
            if row["observed_through_ns"] != row["finished_ns"]:
                raise ValueError("truncated")
        comparison[str(seed)] = {"prefix_224":breakdown(rows[:224]), "observed":breakdown(rows)}
    last = rows[-1]
    if last["status"]!="FAILED" or last["counts"]["native_calls"]["exact"]!=0:
        raise ValueError("terminal status")
    return {"ledger_sha256": PIN, "last_row":comparison,
            "last_phase":last["phase_id"], "total_records":len(records),
            "prefix_ns":sum(r["finished_ns"]-r["started_ns"] for r in rows),
            "last_native_calls":last["counts"]["native_calls"],
            "observed_reader":sum(r["counts"]["reader_calls"]["exact"] for r in records),
            "observed_native":sum(r["counts"]["native_calls"]["exact"] for r in records)}


if __name__ == "__main__":
    print(json.dumps(compute(Path(sys.argv[1]).read_bytes()),sort_keys=True))
