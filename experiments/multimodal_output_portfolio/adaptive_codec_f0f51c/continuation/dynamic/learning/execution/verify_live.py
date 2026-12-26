"""Check the finite rolling-credit proof and every realized aggregate without private media."""

import hashlib
import itertools
import json
import math
from fractions import Fraction as R
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parent
D = 1 << 32


def read(p):
    return json.loads(p.read_text())


def link(directory, name, digest):
    if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
        raise ValueError(name)


def count(record, n):
    p = record["first"]
    k = math.ceil(R(n * p, D))
    m = math.ceil(R(k * record["second"], p))
    return 17 * (k + m) - 8 * n


def proof():
    receipts = read(HERE / "carry_v1.json")
    for name, digest in receipts["versions"].items():
        link(P if name == "selections_v1.json" else HERE, name, digest)
    groups = {}
    for entry in receipts["classes"]:
        for name in entry["roots"]:
            if name in groups:
                raise ArithmeticError("duplicate")
            groups[name] = entry
        n = entry["earliest"]
        p = entry["first"]
        g = entry["second"]
        assert (
            max(count(entry, j) for j in range(n))
            < count(entry, n)
            == entry["general_buffer"]
        )
        if g in (0, p):
            assert entry["tight"] == count(entry, n) == (16 if not g else 32)
            continue
        cycle = entry["cycle"]
        assert len(cycle["balances"]) == 2
        mean = R(cycle["alpha"], D)
        expected = [R(0)] * 3
        for weight, path in zip((1 - mean, mean), cycle["balances"], strict=True):
            assert (
                path[0] == path[-1] == 0
                and len(path) == 18
                and min(path) >= 0
                and max(path) <= 30
            )
            for x, y in itertools.pairwise(path):
                k, r = divmod(x + 8 - y, 17)
                assert r == 0 and k in (0, 1, 2)
                expected[k] += weight / 17
        assert expected[2] == R(g, D)
        assert expected[1] * (1 - R(cycle["skip"], cycle["denominator"])) == R(p - g, D)
        # Derive a feasible potential by longest-path relaxation on all 30 balance states.
        h = [0] * 30
        edges = []
        for s in range(30):
            for j in range(3):
                raw = s + 8 - 17 * j
                if raw >= 0:
                    dst = min(29, raw)
                    edges.append((s, dst, 17 * int(j == 2) - 2 - 4 * (raw - dst)))
        assert len(edges) == cycle["edges"]
        for _ in range(30):
            for x, y, r in edges:
                h[x] = max(h[x], h[y] + r)
        assert all(h[x] >= h[y] + r for x, y, r in edges)
        delta = 17 * R(g, D) - 2 - 4 * (8 - 17 * R(p + g, D))
        assert delta == R(cycle["slack"])
        assert delta * cycle["finite_contradiction"] > 4 * 29 + max(h) - min(h)
    assert len(groups) == 84
    return groups


def check():
    if not __debug__:
        raise RuntimeError("enable assertions")
    groups = proof()
    total = [0] * 4
    tallies = {k: [0] * 6 for k in ("zero", "iid", "phase")}
    maps = {
        f: P
        for f in (
            "delivered_ieo_v1.json",
            "delivered_rav_v1.json",
            "selections_v1.json",
        )
    }
    maps["sender.py"] = P.parent / "native"
    maps["native_v1.json"] = P.parents[1] / "memory/hybrid/native"
    for stage, n in (("ieo", 584), ("rav", 2880)):
        for seed in (17, 71, 131):
            rec = read(HERE / f"real_{stage}_{seed}_v1.json")
            assert (rec["seed"], rec["stage"], rec["requests"]) == (seed, stage, n)
            for name, digest in rec["versions"].items():
                link(maps.get(name, HERE), name, digest)
            assert set(rec["records"]) == {
                str(seed) + tag for tag in ("HP", "HS", "FP")
            }
            for model, data in rec["records"].items():
                assert len(data["sizes"]) == 4 and min(data["sizes"]) > 0
                total = [a + b for a, b in zip(total, data["sizes"], strict=True)]
                for arm, sums in tallies.items():
                    ledger = data["funding"][arm]
                    scores = data["realized"][arm]
                    if arm != "iid":
                        for b, w in enumerate(ledger["root_window"]):
                            assert w <= groups[f"{model}-{b}"]["general_buffer"]
                    if arm == "zero":
                        assert not (any(ledger["root_prefix"]) or scores["sent_peak"])
                    assert sum(ledger["count"]) == n
                    assert scores["reserved_total"] == 73 * n - sum(ledger["residual"])
                    assert scores["sent_total"] <= scores["reserved_total"] <= 99 * n
                    for k, field in enumerate(
                        ("reserved_total", "sent_total", "prepaid", "failure_count")
                    ):
                        sums[k] += scores[field]
                    sums[4] += ledger["negative_count"]
                    sums[5] = max(sums[5], ledger["prefix"])
    print(total, sum(total), tallies)


if __name__ == "__main__":
    check()
