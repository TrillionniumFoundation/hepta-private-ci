"""Validate a digits result without trusting the process's reported aggregate."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from digits import DATA_SHA, SEEDS, SPLIT, summary


def check(path):
    b = path.read_bytes()
    r = json.loads(gzip.decompress(b))
    assert r["schema"] == "digits-wsp-v2" and r["data"] == DATA_SHA and r["split"] == SPLIT
    records = r["records"]
    assert set(records) == {"pair_swapped", "scarcity", "intact"}
    methods = {"pair", "norm_pair", "bias", "ridge", "protected", "no_bias", "random",
               "head_adam", "full_adam", "head_grid", "full_grid"}
    methods |= {"ungated_" + k for k in methods}
    for case, rows in records.items():
        assert [x["seed"] for x in rows] == SEEDS
        for x in rows:
            assert 0 <= x["hits"] <= 400 and np.isfinite(x["nll"]) and x["nll"] >= 0
            assert set(x["metrics"]) == methods
            for k, z in x["metrics"].items():
                assert 0 <= x["hits"] + z["delta"] <= 400
                assert -40 <= z["worst"] <= 40 and z["worst"] <= z["delta"] / 10
                assert np.isfinite(z["nll"]) and z["nll"] >= 0
                assert z["passed"] == (z["delta"] > 0 and z["worst"] >= -2 and z["nll"] <= x["nll"])
                lim = 3610 if "full" in k else 490
                if k.endswith("pair"):
                    lim = 98
                elif k.endswith("no_bias"):
                    lim = 480
                elif k.endswith("bias"):
                    lim = 1
                assert 0 <= z["words"] <= lim
                if not z["dose"]:
                    assert z["delta"] == z["words"] == z["worst"] == 0 and z["nll"] == x["nll"]
    assert summary(records) == r["summary"]
    return r, hashlib.sha256(b).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", type=Path, nargs="+")
    args = p.parse_args()
    baseline = None
    for path in args.files:
        r, sha = check(path)
        print(sha, r["numpy"], r["sklearn"])
        for cases in r["records"].values():
            for item in cases:
                item.pop("wall")
        if baseline is None:
            baseline = r["records"]
        else:
            differences = {}
            for case, rows in r["records"].items():
                for b, x in zip(baseline[case], rows):
                    for k, d in x["metrics"].items():
                        old = b["metrics"][k]
                        for key in d:
                            if d[key] != old[key]:
                                differences[key] = differences.get(key, 0) + 1
            print(json.dumps(differences, sort_keys=True))
