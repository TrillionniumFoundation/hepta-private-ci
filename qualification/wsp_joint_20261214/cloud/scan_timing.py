"""Compare measured optimization times without counting overlapping steps twice."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def load(name):
    return json.loads((BASE / name).read_bytes())


def check():
    jobs = load("scan_receipts.json") + load("scan_masked_receipts.json")
    expected = {j["output_sha256"]: j for j in jobs if j.get("compute_succeeded") is True
                and j.get("study",{}).get("shard")}
    assert len(expected) == 4
    records = load("scan_times.json")
    assert {r["output_sha256"] for r in records} == set(expected) and len(records) == 4
    totals = {}
    for row in records:
        job = expected[row["output_sha256"]]
        for k in ("source_sha256", "params_sha256"):
            assert row[k] == job[k]
        result = row["study"]
        ref = job["study"]
        assert result["shard"] == ref["shard"]["index"]
        scope = ref["shard"]["scope"]
        assert ref["shard"]["dataset"] == "experience65"
        agg = totals.setdefault(scope, dict(trajectories=0, updates=0, training=0., validation=0., worker_wall=0.))
        agg["worker_wall"] += result["wall_seconds"]
        candidates = {c["key"]: c for c in ref["candidates"]}
        for c in result["candidates"]:
            assert c["params_sha256"] == candidates[c["key"]]["params_sha256"]
            assert c["training_rows_seen"] == c["steps"] * 65
            agg["validation"] += c["validation_seconds"]
            if c["steps"] == 300:
                agg["trajectories"] += 1
                agg["updates"] += c["steps"]
                agg["training"] += c["training_seconds"]
    assert all(x["trajectories"] == 4 and x["updates"] == 1200 for x in totals.values())
    return totals


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
