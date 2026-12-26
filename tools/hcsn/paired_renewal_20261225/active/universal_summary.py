"""Recheck the entire 181-case probe without an ML stack."""

from pathlib import Path
import json
import hashlib
import math
from statistics import median, fmean

MODES = ["subject", "relation", "binary", "template", "override"]


def read(p):
    return json.loads(Path(p).read_text())


def verify(name, items):
    rows = []
    for i in range(0, len(items), 32):
        p = read(f"universal_{name}_{i}.json")
        assert p["group"] == name and p["start"] == i
        assert (
            p["ids"]
            == [v["id"] for v in items[i : i + 32]]
            == [v["id"] for v in p["records"]]
        )
        for k, digest in p["source"].items():
            assert hashlib.sha256(Path(k + ".py").read_bytes()).hexdigest() == digest
        rows += p["records"]
    for r in rows:
        s = r["report"]
        assert (
            s["vocabulary"] == 50304
            and s["feasible"]
            and s["conservative"] > 0
            and len(r["output"]) == 64
        )
        assert r["linear"]["training_separation"] >= 4 and r["entity_error"] <= 1e-8
        for a in r["arms"].values():
            assert a["error"] < 1e-4 and len(a["retained"]) == 22
            assert a["near"] == sum(a["retained"][:10]) and a["same"] == sum(
                a["retained"][10:]
            )
            assert a["target"] == (a["margins"][0] > 0) and a["para"] == sum(
                v > 0 for v in a["margins"][1:]
            )
            assert a["strict"] == (
                a["target"] and a["para"] == 2 and all(a["retained"])
            )
            assert sum(a["activated"]) == a["active"]
            assert a["minimum"] is None or a["minimum"] >= 0.25
            assert math.isfinite(a["near_kl"] + a["same_kl"])
        for attr in ["target", "para", "near", "same", "strict", "retained"]:
            assert r["arms"]["subject"][attr] == r["arms"]["override"][attr]
    report = {}
    for mode in MODES:
        a = [r["arms"][mode] for r in rows]
        report[mode] = dict(
            counts={
                k: sum(q[k] for q in a)
                for k in [
                    "target",
                    "para",
                    "near",
                    "same",
                    "strict",
                    "pair",
                    "active",
                    "inactive",
                ]
            },
            strict=[r["id"] for r in rows if r["arms"][mode]["strict"]],
            max_error=max(q["error"] for q in a),
            min_active=min(q["minimum"] for q in a if q["minimum"] is not None),
            off_error=max(q["max_off_error"] or 0 for q in a),
            average_kl={k: fmean(q[k] for q in a) for k in ["near_kl", "same_kl"]},
        )
    return dict(
        n=len(rows),
        known=sum(r["base"]["old"] for r in rows),
        unique_target=len({i["target"] for i in items}),
        min_slack=min(r["report"]["conservative"] for r in rows),
        relation_better=sum(
            r["arms"]["relation"]["strict"] and not r["arms"]["binary"]["strict"]
            for r in rows
        ),
        binary_better=sum(
            r["arms"]["binary"]["strict"] and not r["arms"]["relation"]["strict"]
            for r in rows
        ),
        max_norm=max(r["report"]["norm"] for r in rows),
        medians={
            k: median(r["clock"][k]["cpu"] for r in rows) for k in rows[0]["clock"]
        },
        methods=report,
    )


def run():
    s = read("known_cases.json")
    groups = {
        "known": s["known"],
        "fresh": s["fresh"],
        "third": read("robust_ids.json")["items"],
    }
    assert [len(g) for g in groups.values()] == [21, 64, 96]
    assert len({r["id"] for g in groups.values() for r in g}) == 181
    return {k: verify(k, v) for k, v in groups.items()}


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, indent=1))
