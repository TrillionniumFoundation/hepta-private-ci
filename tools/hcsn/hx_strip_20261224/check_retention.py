"""Verify frozen protocols and raw record digests. Summarize both ten-class runs."""

import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

from fashion_package import DATA
from moment_package import build_moment

DIGESTS = {
    "digits": (
        "a492d08f06fafc2a5790f4e72012a55f02cb3351701f80246fa6742ba313729c",
        "849f9d519e0b4318ca7c8fa9e80d209e7c02061086c70a3f8e52c9af96cd56d4",
    ),
    "fashion": (
        "361b5dc17be4ad1bf6f76e71551dc3a8fff4c0354b085ba8e3ec6a5e89fcd428",
        "53845c26f75b783380bbccbf446585f594bcfb864e6d2fe58a5bbde7aa08cd0e",
    ),
}
MODES = "old new affine merged replay_merged large replay_large bp_old bp_new bp_joint".split()


def audit(name):
    script, original = DIGESTS[name]
    assert sha256(build_moment(name).encode()).hexdigest() == script
    raw = Path(__file__).with_name("retention_" + name + ".json").read_bytes().rstrip()
    assert sha256(raw).hexdigest() == original
    d = json.loads(raw)
    assert d["domain"] == name and d["device"] == "cpu"
    assert d["dataset"] == (
        DATA
        if name == "fashion"
        else "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"
    )
    assert d["n"] == (
        [[27500] * 2, [2500] * 2, [5000] * 2]
        if name == "fashion"
        else [[28046, 26954], [2550, 2450], [5139, 4861]]
    )
    assert d["storage"] == 8 * 513 * (513 + 10) and d["summary_gap"] < 1e-10
    assert 1 <= d["condition"] < 1.3 and d["slope"] > 1.9 and d["step_gap"] < 1e-7
    assert min(d["setup"], d["feature"], *d["moments"].values()) > 0
    rows = d["results"]
    assert [r["seed"] for r in rows] == [11, 37, 83, 127, 211]
    for r in rows:
        assert list(r["scores"]) == MODES
        assert r["shift"] > 0 and r["merge_fit"] > 0
        assert r["recompute_max"] < 1e-5 and r["recompute_changed"] == 0
        for k, q in r["scores"].items():
            assert math.isfinite(q["fit"]) and q["fit"] > 0 and len(bytes.fromhex(q["pred"])) == 32
            for field, total in zip(("valid", "test"), d["n"][1:], strict=True):
                assert all(0 <= a <= n for a, n in zip(q[field], total, strict=True))
            if not k.startswith("bp") and k not in ("merged", "large"):
                assert q["error"] < 1e-9
            if k in ("merged", "large", "replay_merged", "replay_large"):
                assert 0 <= q["rms"] <= q["maximum"]
                assert 0 <= q["flips"] <= 10000 - q["separated"] <= 10000
                a = r["scores"]["affine"]
                assert abs(sum(q["test"]) - sum(a["test"])) <= q["flips"]
                assert (q["pred"] == a["pred"]) == (q["flips"] == 0)
    print(name, d["moments"], "largest recompute", max(v["recompute_max"] for v in rows))
    for k in MODES:
        s = [r["scores"][k] for r in rows]
        old, new = [100 * mean(a["test"][j] for a in s) / d["n"][2][j] for j in range(2)]
        fit = median(
            r["scores"][k]["fit"] + (r["merge_fit"] if k in ("merged", "large", "affine") else 0)
            for r in rows
        )
        print(
            k,
            "old/new/total/val %.4f %.4f %.4f %.4f"
            % (
                old,
                new,
                mean(sum(a["test"]) for a in s) / 100,
                mean(sum(a["valid"]) for a in s) / 50,
            ),
            "s",
            round(fit, 6),
            "flips",
            sum(a.get("flips", 0) for a in s),
        )
    print("hidden shift", min(r["shift"] for r in rows), max(r["shift"] for r in rows))


if __name__ == "__main__":
    for task in DIGESTS:
        audit(task)
