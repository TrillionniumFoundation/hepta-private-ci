"""Run matched HIA v8 integer kernels and fuse first-argmax with action lookup."""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

from game import ALL, HERE, PANELS, data, replay


def source(path, expected):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def declare(kernel, name, n, maximum):
    # Track the vote of the winning slot without first exposing a mutable index.
    def emit(cmp, select, arithmetic, land, *args):
        top, chosen = args[0], args[n]
        for j in range(1, n):
            better = cmp("gt", args[j], top)
            top = select(better, args[j], top)
            chosen = select(better, args[n+j], chosen)
        return chosen
    def reference(*args):
        values = args[:n]
        return args[n + values.index(max(values))]
    spec = {f"s{i}": (0, maximum) for i in range(n)}
    spec.update({f"b{i}": (0, 1) for i in range(n)})
    kernel.port(name, spec, False, emit, reference)


def build(path, generate):
    native = HERE.parent / "native_stream"
    k = source(HERE.parents[1] / "cell-r10/hia/kernel.py",
               "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426")
    base = source(native / "kernels.py",
                  "eb5e55b09a6666eec23288d050c0ca24015764241a4c6cb2b86041699a6eb2e8")
    base.specs(k)
    declare(k, "lead_vote", 16, 1440)
    declare(k, "author_vote", 4, 6000000)
    f = k.build(path, path)
    meta = json.loads((path / "native.json").read_bytes())
    before = json.loads((native / "native.json").read_bytes())
    for key in before:
        assert meta[key] == before[key]
        assert (path / (key + ".hepta")).read_bytes() == (native / (key + ".hepta")).read_bytes()
    for key in ("lead_vote", "author_vote"):
        filename = key + ".hepta"
        if generate:
            (HERE / filename).write_bytes((path / filename).read_bytes())
        assert (HERE / filename).read_bytes() == (path / filename).read_bytes()
    return f, {k: v for k, v in meta.items() if k not in before}


def exercise(f):
    # Every possible tie location, including all equal, and all bit vectors.
    # The tail from index i onward is tied at the highest score.
    comparisons = 0
    for n, left, right, new, top in (
            (16, "leader", "vote", "lead_vote", 1440),
            (4, "author", "propose", "author_vote", 6000000)):
        for i in range(n):
            scores = [0] * i + [top] * (n-i)
            j = f[left](*scores)
            assert j == i
            for mask in range(1 << n):
                votes = tuple((mask >> k) & 1 for k in range(n))
                assert f[new](*scores, *votes) == f[right](j, *votes) == votes[i]
                comparisons += 1
    return comparisons


def run(f):
    reports = {}
    for panel in PANELS:
        calls = 0
        h = hashlib.sha256()
        def callback(rules, votes, leaders, methods, author, past):
            nonlocal calls
            for row, j, v in zip(rules, leaders, methods, strict=True):
                assert j == f["leader"](*row)
                assert v == f["vote"](j, *votes) == f["lead_vote"](*row, *votes)
            assert author == f["author"](*past)
            assert methods[author] == f["propose"](author, *methods) == f["author_vote"](*past, *methods)
            h.update(bytes([*leaders, *methods, author, methods[author]]))
            calls += 1
        matched = 0
        for _, _, windows in data(panel):
            actions = replay(windows, 7, native=callback)[ALL]
            for a, (n, hexdata, _, _) in zip(actions, windows, strict=True):
                matched += sum(v == (y >> 7) for v, y in zip(a, bytes.fromhex(hexdata)[n:], strict=True))
        reports[panel] = dict(points=calls, guard_hits=matched, pairs=5*calls, digest=h.hexdigest())
    return reports


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true")
    args = ap.parse_args()
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory(dir=HERE) as t:
        os.environ["TMPDIR"] = t
        tempfile.tempdir = t
        f, native = build(Path(t), args.generate)
        result = dict(kernels=native, boundary_cases=exercise(f), panels=run(f))
        transcript = json.dumps(result, sort_keys=True, indent=2) + "\n"
        dest = HERE / "fusion.json"
        if args.generate:
            dest.write_bytes(transcript.encode())
        assert dest.read_bytes() == transcript.encode()
        print(transcript)


if __name__ == "__main__":
    main()
