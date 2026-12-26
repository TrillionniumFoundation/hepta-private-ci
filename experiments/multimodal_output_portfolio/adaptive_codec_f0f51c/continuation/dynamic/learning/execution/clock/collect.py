"""Bind the complete periodic checks to the installed table and HIA image."""

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "carry_v1.json"
LOCK = HERE / "clock_v1.json"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def sources():
    return {
        p.name: digest(p)
        for p in (
            REF,
            Path(__file__),
            HERE / "reserve.hia",
            HERE / "build_clock.py",
            HERE / "sweep.c",
            HERE / "METHOD_ZH.md",
        )
    }


def check(r):
    if not __debug__:
        raise RuntimeError("assertions required")
    assert sources() == r["sources"]
    a = r["artifact"]
    assert a["source"] == digest(HERE / "reserve.hia") and a["builder"] == digest(
        HERE / "build_clock.py"
    )
    assert len(r["sweeps"]) == 3
    table = read(REF)
    arms = {}
    for item in table["classes"]:
        p, g = item["first"], item["second"]
        k = 0 if g == 0 else 1 if g == p else 2
        assert k not in arms
        arms[k] = item
    for k, q in enumerate(r["sweeps"]):
        row = arms[k]
        p, g = row["first"], row["second"]
        n = 1 << 32
        divider = math.gcd(n, p, g)
        assert q["class"] == k and q["period"] == n // divider == 1 << (29 + k)
        assert [x * divider for x in q["counts"]] == [n - p, p - g, g]
        assert q["balance"] == 8 * q["period"] - 17 * (
            q["counts"][1] + 2 * q["counts"][2]
        )
        assert q["min"] == 0 and q["drawdown"] == (16, 32, 30)[k] and q["invalid"] == 4
        assert q["drawdown"] == row.get("tight", row.get("cycle", {}).get("tight"))
        # A wrapped window starts before and finishes after at least one period.
        assert q["max"] - q["balance"] <= q["drawdown"]
    print(
        sum(x["period"] for x in r["sweeps"]),
        sum(x["invalid"] for x in r["sweeps"]),
        a["text"],
    )


def collect(directory):
    a = read(directory / "artifact.json")
    if digest(directory / "reserve.so") != a["library"]:
        raise ValueError("executable changed")
    r = {
        "artifact": a,
        "sweeps": [read(directory / f"sweep{i}.json") for i in range(3)],
        "sources": sources(),
    }
    check(r)
    with LOCK.open("x") as f:
        print(json.dumps(r, sort_keys=True, indent=2), file=f)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        collect(Path(sys.argv[1]))
    else:
        check(read(LOCK))
