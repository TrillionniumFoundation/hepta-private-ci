"""Compile and compare R10's terminal policy and an equivalent HIA specialization.

Run with Python 3 on Linux x86-64 and GNU ld. Never use -O. See architecture.md.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import random
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
U = 1 << 32
PINS = {
    "hia/kernel.py": "cbc26478bbb9b38b641f75a0605570619c2088e7",
    "hia/input/hia_sources.zip": "04a7f1e3ae63d2fb78280691f43ff30495674378",
    "hia/input/upstream.json": "edff238889123651c995d5dea03d6eeaf3baaad2",
    "hia/native.json": "e68697f8e5e51df05777f7deebbd4576d8e4f613",
    "rust/native.tsv": "c64f3e735444b66952656f23c7809a0e416c31a4",
    "rust/events.expected": "95de8dfe7e483a17c23be0233029951381ae6317",
}


def load(base):
    for relative, expected in PINS.items():
        body = (base / relative).read_bytes()
        oid = hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest()
        if oid != expected:
            raise ValueError(f"Unexpected R10 input {relative} at {oid}")
    spec = importlib.util.spec_from_file_location("kernel", base / "hia/kernel.py")
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    k.port(
        "fused",
        dict(fast=k.q, slow=k.q, n=k.count, available=k.bit),
        False,
        lambda cmp, sel, ar, land, x, y, n, ok: sel(
            land(cmp("eq", ok, 1), cmp("gt", ar("mul", ar("sub", y, x), n), 2 * U)),
            1, 0,
        ),
        lambda x, y, n, ok: bool(ok and n * (y - x) > 2 * U),
    )
    return k


def boundary():
    for n in range(4097):
        b = (2 * U) // max(1, n)
        for d in sorted({-2 * U, -1, 0, 1, b - 1, b, b + 1, 2 * U}):
            if abs(d) <= 2 * U:
                for ok in (0, 1):
                    yield max(0, -d), max(0, d), n, ok


def evaluate(k, f, base):
    c = Counter()
    for x, y, n, ok in boundary():
        margin = f["pred"](x, y)
        proposal = f["ctrl"](margin, n)
        a = f["verify"](proposal, margin, n, ok)
        assert a == f["verify"](1, margin, n, ok)
        assert a == f["fused"](x, y, n, ok) == int(ok and n * (y - x) > 2 * U)
        c["cases"] += 1
        c["no_verify_changes"] += a != (ok and proposal)
    assert c == Counter(cases=65544, no_verify_changes=12288)
    rewards = defaultdict(list)
    for row in (base / "rust/events.expected").read_text().splitlines():
        _, group, arm, _, _, ans, target, y = row.split()
        assert f["learn"](int(ans), int(target), int(arm == "read")) - k.V == int(y)
        rewards[group, arm].append(int(y))
    assert len(rewards) == 4 and {len(v) for v in rewards.values()} == {48}
    q = {key: round(Fraction(sum(v), len(v))) for key, v in rewards.items()}
    t = Counter()
    for row in (base / "rust/native.tsv").read_text().splitlines():
        _, group, gap, x, y, buy, ans, target = row.split()
        x, y, buy = map(int, (x, y, buy))
        assert (x, y) == (q[group, "fast"], q[group, "read"])
        i = f["perc"](int(gap))
        assert i == int(group == "hard") and k.choose(f, i, [48, 48], x, y) == buy
        m = f["pred"](x + U, y + U)
        t["count"] += 1
        t["purchases"] += buy
        t["hits"] += ans == target
        t["constant_n_and_ask_changes"] += f["verify"](1, m, 48, 1) != buy
        t["no_verify_changes"] += f["ctrl"](m, 48) != buy
        t["forced47_changes"] += k.choose(f, i, [47, 47], x, y) != buy
        t["state_gate_changes"] += i != buy
        t["fused_changes"] += f["fused"](x + U, y + U, 48, 1) != buy
    assert (t["count"], t["hits"], t["purchases"], t["forced47_changes"]) == (24, 16, 12, 12)
    assert not any(v for k, v in t.items() if k.endswith("_changes") and k != "forced47_changes")
    return {
        "means": {f"{g}/{a}": v for (g, a), v in q.items()},
        "threshold_tests": dict(c),
        "recorded_panel": dict(t),
    }


def benchmark(f, path):
    pred, ctrl, verify, fused = [f[key] for key in ("pred", "ctrl", "verify", "fused")]

    def original(x, y, n, ok):
        m = pred(x, y)
        return verify(ctrl(m, n), m, n, ok)

    def remove_ctrl(x, y, n, ok):
        return verify(1, pred(x, y), n, ok)

    def one_call(x, y, n, ok):
        return fused(x, y, n, ok)

    functions = dict(original=original, remove_ctrl=remove_ctrl, fused=one_call)
    rng = random.Random(8372)
    inputs = list(boundary())
    rng.shuffle(inputs)
    inputs = inputs[:8192]
    expected = [int(ok and n * (y - x) > 2 * U) for x, y, n, ok in inputs]
    for fn in functions.values():
        assert [fn(*args) for args in inputs] == expected
    rows = []
    for i in range(30):
        order = list(functions)
        rng.shuffle(order)
        times = {}
        for name in order:
            fn = functions[name]
            start = time.perf_counter_ns()
            actual = [fn(*args) for args in inputs]
            times[name] = time.perf_counter_ns() - start
            assert actual == expected
        rows.append(dict(pair=i, order="/".join(order), calls=len(inputs), **times))
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name in functions:
        print(name, "median_ns_per_decision", statistics.median(x[name] / x["calls"] for x in rows),
              "median_paired_ratio", statistics.median(x["original"] / x[name] for x in rows),
              "faster", sum(x[name] < x["original"] for x in rows), file=sys.stderr)


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, default=HERE.parent)
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--generate", action="store_true", help="regenerate fused.hepta")
    opts = parser.parse_args()
    k = load(opts.base)
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as out:
        f = k.build(Path(tmp), Path(out))
        meta = json.loads((Path(out) / "native.json").read_text())
        reference = json.loads((opts.base / "hia/native.json").read_text())
        assert {name: value for name, value in meta.items() if name != "fused"} == reference
        for name in reference:
            assert (Path(out) / f"{name}.hepta").read_bytes() == (
                opts.base / f"hia/{name}.hepta"
            ).read_bytes()
        source = (Path(out) / "fused.hepta").read_bytes()
        if opts.generate:
            (HERE / "fused.hepta").write_bytes(source)
        assert source == (HERE / "fused.hepta").read_bytes()
        stats = evaluate(k, f, opts.base)
        stats["fused"] = meta["fused"]
        stats["original_native_checks"] = sum(v["samples"] for v in reference.values())
        print(json.dumps(stats, sort_keys=True, indent=2))
        if opts.timing:
            benchmark(f, opts.timing)


if __name__ == "__main__":
    main()
