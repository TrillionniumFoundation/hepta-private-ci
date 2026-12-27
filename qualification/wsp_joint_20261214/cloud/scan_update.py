"""Validate later collected SCAN jobs against the fixed initial comparison."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import scan_extension as ext


def run(snapshot):
    records = json.loads(snapshot.read_bytes())
    old_read = ext.read
    # Replace only the supplemental input during this process, preserving
    # original package results and the original two-shard baseline.
    def reader(name):
        if name == "scan_additional_receipts.json":
            return records
        return old_read(name)
    stream = StringIO()
    try:
        ext.read = reader
        with redirect_stdout(stream):
            ext.main()
    finally:
        ext.read = old_read
    value = json.loads(stream.getvalue())
    cube = old_read("scan_validation_cube.json")
    checks = {}
    for j in records:
        if j.get("state") != "COLLECTED" or not j.get("compute_succeeded"):
            continue
        r = j["study"]
        i = r["shard"]["index"]
        assert i in value["shards"] and i >= 2
        expected_dataset = ["experience65", "rules1024_plus_experience65"][i // 4]
        expected_scope = ["full","program_mask_257"][(i // 2) % 2]
        assert r["shard"]["dataset"] == expected_dataset and r["shard"]["scope"] == expected_scope
        assert all(c["dataset"] == expected_dataset and c["scope"] == expected_scope for c in r["candidates"])
        assert r["device"]["device"] == "cuda"
        for c in r["candidates"]:
            for side in ("new", "old"):
                t = c["validation"][side]
                base = cube["arms"]["000"]["metrics"][side]
                assert t["n"] == base["n"]
                assert round(t["n"] * t["em_child"]) == round(base["n"] * base["em_child"]) + t["fixed"] - t["broken"]
        checks[i] = dict(device=r["device"]["name"], scope=expected_scope,
                         dataset=expected_dataset, max_changed=max(c["changed"] for c in r["candidates"]),
                         min_changed=min(c["changed"] for c in r["candidates"]))
    value["additional_checks"] = checks
    return value


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2))
