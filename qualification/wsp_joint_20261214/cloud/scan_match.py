"""Describe matched C cells across additional grammar and experience-only."""
import json
import sys
from pathlib import Path
from scan_extension import read
from scan_fixed import audit, summarize


def match(path):
    records = read("scan_receipts.json") + json.loads(path.read_bytes())
    valid = set(audit(path)["shards"])
    cells = {}
    for j in records:
        if not j.get("compute_succeeded") or j.get("state") != "COLLECTED":
            continue
        r = j.get("study") or {}
        i = r.get("shard", {}).get("index")
        if i in valid:
            if i >= 2:
                protocol = r["protocol"]
                assert protocol["commands_sha256"] == "7535031780ca556b4596db563bac9022ffd5d8e35ea9171af06634c543888bc4"
                assert protocol["experience_sha256"] == "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255"
                assert protocol["experience_heldout_overlap"] == protocol["grammar_heldout_overlap"] == 0
                assert protocol["data_seed"] == 20261214 and protocol["grammar_examples"] == 1024
                assert protocol["primary_fixed"] == dict(lr=.001, steps=300)
                assert all(c["training_rows_seen"] == c["steps"] * (1089 if i >= 4 else 65) for c in r["candidates"])
            cells[i] = {(c["lr"],c["steps"]): c for c in r["candidates"]}
    report = {}
    for i in sorted(valid):
        if i >= 4 or i+4 not in valid:
            continue
        left, right = cells[i], cells[i+4]
        assert left.keys() == right.keys()
        pairs = []
        for xy in sorted(left):
            a, b = left[xy], right[xy]
            assert a["scope"] == b["scope"]
            assert a["dataset"] == "experience65" and b["dataset"] == "rules1024_plus_experience65"
            x, y = summarize(a), summarize(b)
            pairs.append(dict(lr=xy[0], steps=xy[1], exp_new=x["new"], exp_old=x["old"],
                              augmented_new=y["new"], augmented_old=y["old"],
                              delta_new=y["new"]-x["new"], delta_old=y["old"]-x["old"],
                              both_retained=min(x["old"],y["old"])>=992))
        report[f"{i},{i+4}"] = pairs
    return report


if __name__ == "__main__":
    print(json.dumps(match(Path(sys.argv[1])), indent=2))
