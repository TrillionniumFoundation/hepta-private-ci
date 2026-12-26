"""Verify the paired trials and separate the floating point test from the analytic bound."""

import hashlib
import json
import math
import statistics
from pathlib import Path

from certificate24 import F, envelope

SEEDS = (17, 71, 131)
KINDS = "HRF"


def avg(rows):
    return statistics.fmean(rows)


def confirm(source):
    data = json.loads(source.read_text())
    if (
        data["device"] != "cpu"
        or data["cuda"] is not None
        or [
            data[k]
            for k in (
                "train",
                "test",
                "train_seed",
                "test_seed",
                "batch",
                "warm",
                "more",
            )
        ]
        != [4096, 2048, 275991, 731094, 384, 96, 32]
    ):
        raise ValueError("wrong configuration")
    records = {(r["seed"], r["kind"]): r for r in data["trials"]}
    if len(data["trials"]) != 9 or set(records) != {
        (i, k) for i in SEEDS for k in KINDS
    }:
        raise ValueError("incomplete design")
    for r in records.values():
        if [r["warm"]["steps"], r["S"]["fit"]["steps"], r["E"]["fit"]["steps"]] != [
            96,
            32,
            32,
        ]:
            raise ValueError("incomplete trajectory")
        for x in (r["start"], r["parent"], r["S"]["test"], r["E"]["test"]):
            q = x["quality"]
            if not (
                len(q) == 4
                and 0 <= x["weakest"] <= min(q) <= max(q) <= 1
                and 0 <= x["J"] <= 39 / 256
                and 0 <= x["soft"] <= 39 / 256
                and 0 < x["loss"] < math.inf
            ):
                raise ArithmeticError("metric bounds")
    tests = data["qualification"]
    if [t["scale"] for t in tests] != [0, 0.8, 4, 16]:
        raise ValueError("stress levels")
    bound = envelope(limit=F(1000000000001, 10**12))
    lower = min(x["lower"] for x in bound)
    upper = max(x["upper"] for x in bound)
    for t in tests:
        if (
            t["pairs"] != 256
            or t["jacobians"] != 12
            or t["max_gain"] > 0.125
            or t["feedback"] > 1 + 1e-12
            or t["inverse_error"] > 1e-10
            or t["directional_error"] > 1e-7
            or not lower <= t["ratio"][0] <= t["ratio"][1] <= upper
        ):
            raise ArithmeticError("verification")
    result = {
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "steps": 9 * 160,
        "elapsed": data["seconds"],
        "expanded_range": [lower, upper],
        "inverse": max(t["inverse_error"] for t in tests),
        "directional": max(t["directional_error"] for t in tests),
    }
    summary = {}
    gains = {}
    series = {}
    for k in KINDS:
        rows = [records[i, k] for i in SEEDS]
        p = {r["parameters"] for r in rows}
        assert len(p) == 1
        summary[k] = {
            "parameters": p.pop(),
            "seconds": avg(
                r["warm"]["seconds"]
                + r["S"]["fit"]["seconds"]
                + r["E"]["fit"]["seconds"]
                for r in rows
            ),
        }
        for stage in ("start", "parent", "S", "E"):
            x = [
                r[stage] if stage in ("start", "parent") else r[stage]["test"]
                for r in rows
            ]
            fields = {
                name: avg(a[name] for a in x)
                for name in ("J", "soft", "weakest", "loss")
            }
            for name in ("quality", "last"):
                fields[name] = [avg(a[name][j] for a in x) for j in range(4)]
            summary[k][stage] = fields
            series[k + stage] = [a["J"] for a in x]
    for lhs, rhs in [
        ("HE", "HS"),
        ("RE", "RS"),
        ("FE", "FS"),
        ("HE", "RE"),
        ("HE", "FE"),
        ("HS", "RS"),
        ("HS", "FS"),
        ("RE", "FE"),
    ]:
        d = [a - b for a, b in zip(series[lhs], series[rhs], strict=True)]
        gains[lhs + "-" + rhs] = {"paired": d, "mean": avg(d)}
    return {**result, "by_kind": summary, "difference": gains}


if __name__ == "__main__":
    print(
        json.dumps(
            confirm(Path(__file__).with_name("initial_cpu_v1.json")),
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )
