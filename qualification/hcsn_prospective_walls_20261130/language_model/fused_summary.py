"""Recheck full 2M CPU trials from per-block cross-entropies and timing receipts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median


def summarize(folder):
    pairs = []
    hashes = {}
    for seed in (17, 41, 73):
        arms = {}
        for arm in ("physical", "fused"):
            path = folder / f"{arm}-{seed}.json"
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            data = json.loads(path.read_text())
            assert (data["implementation"], data["seed"]) == (arm, seed)
            assert data["training_targets"] == 2097152
            assert max(data["causal"]) == 0
            for partition in ("validation", "test"):
                scores = data[partition]
                assert len(scores["chunk_nll"]) == 1024 and scores["n"] == 65536
                assert abs(mean(scores["chunk_nll"])/math.log(2) - scores["bpc"]) < 1e-12
            arms[arm] = data
        ordinary, fused = arms["physical"], arms["fused"]
        assert ordinary["affinity"] == fused["affinity"]
        assert ordinary["input_train_sha256"] == fused["input_train_sha256"]
        pairs.append({
            "seed":seed, "cpu":ordinary["affinity"],
            "fit_seconds":[ordinary["fit_seconds"], fused["fit_seconds"]],
            "fit_speedup":ordinary["fit_seconds"]/fused["fit_seconds"],
            "cold_complete_seconds":[ordinary["cold_complete_seconds"],fused["cold_complete_seconds"]],
            "cold_speedup":ordinary["cold_complete_seconds"]/fused["cold_complete_seconds"],
            "peak_rss_kib":[ordinary["peak_rss_kib"],fused["peak_rss_kib"]],
            "validation":[ordinary["validation"]["bpc"],fused["validation"]["bpc"]],
            "test":[ordinary["test"]["bpc"],fused["test"]["bpc"]]
        })
    max_gap = max(abs(pair[key][0]-pair[key][1]) for pair in pairs for key in ("validation","test"))
    return {"pairs":pairs, "sha256":hashes, "max_held_abs_gap_bpb":max_gap,
            "passed_registered_gate":max_gap<=.05 and all(pair["fit_speedup"]>1 for pair in pairs),
            "median_fit_speedup":median(pair["fit_speedup"] for pair in pairs),
            "median_cold_speedup":median(pair["cold_speedup"] for pair in pairs)}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("receipts",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(summarize(a.receipts),indent=2,allow_nan=False)+"\n")
