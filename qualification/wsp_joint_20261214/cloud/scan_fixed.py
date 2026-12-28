"""Recompute local C choices and verify fixed-arm identity without accessing F."""
from pathlib import Path
import json
import sys
from scan_update import run as check
from scan_extension import read


def summarize(c):
    return dict(key=c["key"], params_sha256=c["params_sha256"], changed=c["changed"],
                new=c["validation"]["new"]["fixed"],
                old=round(c["validation"]["old"]["em_child"] * 1000),
                new_token=c["validation"]["new"]["token_acc_child"])


def audit(new_file):
    preflight = check(new_file)
    seen = {}
    records = read("scan_receipts.json") + json.loads(new_file.read_bytes())
    for job in records:
        if job.get("state") != "COLLECTED" or not job.get("compute_succeeded"):
            continue
        r = job.get("study") or {}
        if not r.get("shard"):
            continue
        i = r["shard"]["index"]
        assert i not in seen and i in range(8)
        assert r["shard"]["phase"] == "C-only" and not r["shard"]["F_predictions_evaluated"]
        assert r["source_commit"] == "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
        assert r["inputs"]["program_sha256"] == "b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320"
        cs = r["candidates"]
        lookup = {c["key"]: c for c in cs}
        assert len(lookup) == len(cs) == 8
        # Re-evaluate original-inclusive selection with integer EM counts.
        base = (0, 997, 0, 0, "original")
        scores = []
        fixed = []
        for c in cs:
            name = f"{c['dataset']}:{c['scope']}:{c['lr']}:{c['steps']}"
            assert c["key"] == name
            m = summarize(c)
            if m["old"] >= 992:
                scores.append((m["new"], m["old"], -c["steps"], -c["lr"], name))
            if (c["lr"], c["steps"]) == (.001, 300):
                fixed.append(name)
        choice = max([base] + scores)[-1]
        assert len(fixed) == int(i % 2 == 0)
        assert choice == r["local_C_selected"] and fixed == r["fixed_primary"]
        models = r["parameter_artifact"]["models"]
        assert r["parameter_artifact"]["public_benchmark_only"]
        assert set(models) == (set(fixed) | {choice}) - {"original"}
        for key, info in models.items():
            assert info["params_sha256"] == lookup[key]["params_sha256"]
        seen[i] = dict(local_choice=choice, eligible=len(scores),
                       fixed_C=summarize(lookup[fixed[0]]) if fixed else None)
    assert sorted(seen) == preflight["shards"]
    return dict(shards=dict(sorted(seen.items())), candidates=8 * len(seen),
                missing=sorted(set(range(8)) - set(seen)), F_readout=False)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
