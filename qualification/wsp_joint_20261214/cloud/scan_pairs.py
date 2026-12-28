"""Sharp paired outcome bounds from marginal exact counts on matching rows."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def count(metric):
    return round(metric["em_child"] * metric["n"])


def pairs(n, a, b):
    # For two success sets of sizes a and b in n examples, every integer
    # intersection in this interval is achievable. The endpoints are coupled.
    lower = max(0, a + b - n)
    upper = min(a, b)
    assert 0 <= lower <= upper
    return dict(n=n, edit=a, gradient=b, paired_net=a-b, both=[lower, upper],
                edit_only=[a-upper, a-lower], gradient_only=[b-upper, b-lower])


def run(files):
    source = json.loads((ROOT / "scan_validation_cube.json").read_bytes())
    arms = source["arms"]
    target = arms["111"]["metrics"]["new"]
    baseline = arms["000"]["validation_prediction_sha256"]
    n = target["n"]
    groups = {}
    seen = set()
    for f in files:
        for r in json.loads(Path(f).read_bytes()):
            if not r.get("compute_succeeded") or r.get("state") != "COLLECTED":
                continue
            x = r.get("study") or {}
            if not x.get("shard"):
                continue
            assert x["baseline_prediction_sha256"] == baseline and x["original_unchanged"]
            assert x["complete"] and not x["shard"]["F_predictions_evaluated"]
            for c in x["candidates"]:
                assert c["key"] not in seen
                seen.add(c["key"])
                k = c["dataset"] + "/" + c["scope"]
                group = groups.setdefault(k, [])
                v = c["validation"]
                assert v["new"]["n"] == n and v["old"]["n"] == 1000
                group.append((count(v["new"]), count(v["old"]), -c["steps"], -c["lr"], c["key"]))
    out = {}
    for key, group in groups.items():
        eligible = [c for c in group if c[1] >= 992]
        out[key] = dict(candidates=len(group), eligible=len(eligible))
        for mode, rows in [("all", group), ("old_retained", eligible)]:
            if rows:
                best = max(rows)
                out[key][mode] = dict(key=best[-1], old_hits=best[1], **pairs(n, count(target), best[0]))
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1:]), indent=2))
