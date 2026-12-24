"""Verify bytes, paired first stages, independent summaries and old/new test partitions."""

import json
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

import torch
from rehearsal import pack, unpack
from moment_editor import moments


def roundtrip():
    torch.manual_seed(471)
    z = torch.rand(119, 8, 64)
    a = moments(z, torch.arange(119) % 10)
    buf = pack(a)
    assert buf.numel() * buf.element_size() == 547884
    restored = unpack(buf)
    for x, y in zip(a, restored, strict=True):
        assert torch.equal(x.float().double(), y)
    for other in (buf[1:], buf.double()):
        try:
            unpack(other)
        except ValueError:
            continue
        raise AssertionError("invalid summary")


def main():
    torch.set_num_threads(1)
    roundtrip()
    assert (
        sha256(Path("rehearsal.py").read_bytes()).hexdigest()
        == "5216010e4d316e95f2f394cb1998a07f2a12cb0a4d15a0f28b8e3c5b28467ce1"
    )
    for name, digest in zip(
        ["digits", "fashion"],
        [
            "46a96ad98952832da26acfe66c07fd63c58c4e084401251a7c95f41e9c2895f2",
            "4f0b3486bd88c0403c43384fd456a43314248e9d038d0e47777c438219964065",
        ],
        strict=True,
    ):
        raw = Path("rehearsal_" + name + ".json").read_bytes()
        assert sha256(raw).hexdigest() == digest
        r = json.loads(raw)
        original = json.loads(Path("retention_" + name + ".json").read_text())
        assert r["domain"] == name and r["dataset"] == original["dataset"] and r["epochs"] == 6
        assert r["device"] == "cpu" and r["budgets"] == {"full": 2146392, "compact": 547884}
        assert min(r["old_moments"], r["new_moments"], r["pack"]) > 0
        keys = ("test", "valid", "pred")
        for row, ref in zip(r["results"], original["results"], strict=True):
            assert row["seed"] == ref["seed"]
            for k in keys:
                assert row["previous"][k] == ref["scores"]["bp_old"][k]
            for label, p in row["arms"].items():
                assert p["images"] == r["budgets"][label] // 785
                assert p["payload"] == p["images"] * 785 and len(bytes.fromhex(p["digest"])) == 32
                assert sum(p["classes"]) == p["images"] and len(p["classes"]) == 5
                assert p["build"] > 0 and p["feature"] > 0
                for method in ["bp", "estimated", "summary"]:
                    s = p[method]
                    assert s["fit"] > 0 and len(bytes.fromhex(s["pred"])) == 32
                    for field, count in zip(("valid", "test"), original["n"][1:], strict=True):
                        assert all(0 <= t <= c for t, c in zip(s[field], count, strict=True))
                for k in keys:
                    assert p["summary"][k] == ref["scores"]["merged"][k]
        for label in ("full", "compact"):
            arms = [row["arms"][label] for row in r["results"]]
            for mode in ("bp", "estimated", "summary"):
                a = [p[mode] for p in arms]
                tm = median(
                    p[mode]["fit"]
                    + (p["feature"] if mode != "summary" else 0)
                    + (r["new_moments"] if mode != "bp" else 0)
                    for p in arms
                )
                print(
                    name,
                    label,
                    mode,
                    "accuracies",
                    *[
                        round(100 * mean(q["test"][i] for q in a) / n, 3)
                        for i, n in enumerate(original["n"][2])
                    ],
                    round(mean(sum(q["test"]) for q in a) / 100, 3),
                    "update",
                    round(tm, 4)
                )
            print(
                "paired test deltas",
                [sum(t["summary"]["test"]) - sum(t["bp"]["test"]) for t in arms],
            )


if __name__ == "__main__":
    main()
