"""Check synthetic device records against the CPU reference and trained grading commitments."""

import hashlib
import json
import statistics
from pathlib import Path

from bundle_short import source


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run():
    cpu = read("cpu_v1.json")
    gpu = read("t4_v1.json")
    trained = read("trained_v1.json")
    assert (
        hashlib.sha256(source()).hexdigest()
        == "6b704fa1a02dda8bfb826f62753692db7d1688cf92e9d84c54670a1553b56be1"
    )
    assert (
        digest("t4_v1.json")
        == "724950c477bdb2b03158fab0f89f0c0f1eae82edfb9d849e57bc163680584bfd"
    )
    assert (
        gpu["device"] == "cuda" and gpu["gpu"] == "Tesla T4" and gpu["cuda"] == "13.0"
    )
    assert cpu["device"] == "cpu" and len(cpu["parity"]) == 5
    for a, b in zip(cpu["parity"], gpu["parity"], strict=True):
        for k in ("n", "scale", "seed", "sizes"):
            assert a[k] == b[k]
        for p in (a, b):
            assert max(p["errors"].values()) < 2e-11
        assert abs(a["value"] - b["value"]) < 2e-11
        for x, y in zip(a["gradient_norms"], b["gradient_norms"], strict=True):
            assert abs(x - y) < 2e-11
    assert gpu["sizes"] == [64, 512, 2048, 8192] and gpu["repeat"] == 8
    assert len(gpu["profiles"]) == 8
    for k, q in enumerate(gpu["profiles"]):
        assert q["batch"] == gpu["sizes"][k // 2] and q["train"] == bool(k % 2)
        assert q["absolute_error"] < 1e-10
        for method in ("physical", "compact"):
            times = q["seconds"][method]
            peak = q["peak_extra"][method]
            assert len(times) == len(peak) == 8 and min(peak) > 0 and min(times) > 0
            assert statistics.median(times) == q["median"][method]
        assert (
            q["median"]["compact"] / q["median"]["physical"]
            == q["compact_over_physical"]
        )
    assert trained["primary"] == digest("../lock_v1.json")
    assert all(digest(k) == s for k, s in trained["code"].items())
    assert trained["training_requests"] == 4584
    lock = read("../lock_v1.json")
    assert len(trained["results"]) == 6
    for name, rec in trained["results"].items():
        assert max(rec["errors"].values()) < 1e-12
        assert rec["grade_changes"] == [0] * 4 and rec["precision"] == 0
        assert (
            rec["grade_digest"] == rec["base_digest"] == lock["rules"][name]["grades"]
        )
    print("five synthetic pairs, eight timing pairs, six training tables verified")


if __name__ == "__main__":
    run()
