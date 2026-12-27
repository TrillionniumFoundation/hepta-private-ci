"""Recompute public summary and all CPU/Colab comparisons from aggregate observations."""
import hashlib
import json
from pathlib import Path

from digits import summary

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_bytes())


def check():
    receipt = load("colab_check.json")
    assert hashlib.sha256((HERE / "digits.py").read_bytes()).hexdigest() == receipt["cloud"]["source_sha256"]
    cpu = load("cpu_seeds.json")
    cloud = load("colab_seeds.json")
    assert summary(cpu) == load("digits_local.json")
    assert set(cpu) == set(cloud) == set(receipt["metrics"])
    total, max_error = 0, 0.
    for case in cpu:
        diffs = []
        assert len(cpu[case]) == len(cloud[case]) == 10
        for a, b in zip(cpu[case], cloud[case]):
            assert a["seed"] == b["seed"] and a["hits"] == b["hits"]
            assert set(a["metrics"]) == set(b["metrics"])
            for name, v in a["metrics"].items():
                w = b["metrics"][name]
                assert set(v) == set(w)
                diffs.append({k: abs(v[k] - w[k]) for k in w})
        counts = {k: sum(int(d[k] > 0) for d in diffs) for k in diffs[0]}
        error = max(d["nll"] for d in diffs)
        assert all(counts[k] == 0 for k in counts if k != "nll")
        assert error < 1e-12
        assert receipt["metrics"][case] == {
            "comparisons": len(diffs), "disagreements": counts, "max_nll_error": error,
            "max_gain_count_error": max(d["delta"] for d in diffs)}
        total += len(diffs)
        max_error = max(max_error, error)
    assert total == 660
    print(total, max_error)


if __name__ == "__main__":
    check()
