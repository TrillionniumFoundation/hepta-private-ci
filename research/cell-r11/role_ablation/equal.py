"""End-to-end native rerun of the alternative four-rule readout on frozen inputs."""
import argparse
import csv
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from fuse import source
from game import ALL, HERE, PANELS, data, replay


def emit(cmp, select, arith, land, tie, *bits):
    count = tie
    for bit in bits:
        count = arith("add", count, bit)
    return select(cmp("ge", count, 3), 1, 0)


def build(folder, generate):
    path = HERE.parent / "native_stream"
    sys.path.insert(0, str(path))
    import kernels
    from stream import Window
    k = source(HERE.parents[1] / "cell-r10/hia/kernel.py",
               "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426")
    kernels.specs(k)
    k.port("equal_rule", {key: (0, 1) for key in ["tie", "a", "b", "c", "d"]},
           False, emit, lambda tie, *b: int(sum(b)>2 or (sum(b)==2 and tie)))
    f = k.build(folder, folder)
    meta = json.loads((folder / "native.json").read_text())
    new = meta.pop("equal_rule")
    assert meta == json.loads((path / "native.json").read_text())
    name = "equal_rule.hepta"
    if generate:
        (HERE/name).write_bytes((folder/name).read_bytes())
    assert (HERE/name).read_bytes() == (folder/name).read_bytes()
    for encoded in range(32):
        bit = [(encoded >> j) & 1 for j in range(5)]
        a = sum(bit[1:])
        assert f["equal_rule"](*bit) == (bit[0] if a == 2 else int(a > 2))
    return Window, f, new


def test(Window, f, name):
    total = original = paired = raw = without_guard = 0
    switched = up = down = 0
    digest = hashlib.sha256()
    for _, _, windows in data(name):
        past = [0] * 4
        schedules = []
        for n, payload, source_bits, gap in windows:
            worker = Window(f, past, bytes.fromhex(source_bits), gap, n)
            wallet = 1
            actions = []
            diff = 0
            for record in bytes.fromhex(payload):
                ctx, _, _, _, replies = worker.predict(record & 127)
                if replies:
                    baseline, old, prior, *methods = replies
                    candidate = f["equal_rule"](ctx & 1, *methods)
                    actual = f["guard"](wallet, candidate, baseline)
                    assert actual in (0, 1)
                    actions.append([old, prior, actual, candidate])
                y = record >> 7
                worker.settle(y)
                if replies:
                    total += 1
                    original += old == y
                    paired += actual == y
                    raw += candidate == y
                    without_guard += prior == y
                    switched += old != actual
                    up += old != y and actual == y
                    down += old == y and actual != y
                    wallet = f["settle"](wallet, actual, baseline, y)
                    diff += (actual == y) - (baseline == y)
                    assert wallet == 1 + diff and wallet >= 0
                    digest.update(bytes([actual]))
            schedules.append(actions)
            past = worker.close()
        compare = replay(windows, 7)
        for i, k in enumerate([ALL, ALL ^ 32, ALL ^ 16, ALL ^ 16 ^ 32]):
            assert [bytes(t[i] for t in aa) for aa in schedules] == compare[k]
    assert switched == up + down and paired - original == up - down
    with (HERE / "masks.csv").open() as src:
        row = next(r for r in csv.DictReader(src) if r["panel"] == name and r["key"] == "111")
        assert digest.hexdigest() == row["action_sha256"] and int(row["hits"]) == paired
    return dict(total=total, original_guard=original, equal_guard=paired, original_raw=without_guard,
                equal_raw=raw, changed=switched, gains=up, losses=down, digest=digest.hexdigest())


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        os.environ["TMPDIR"] = tmp
        tempfile.tempdir = tmp
        Window, f, meta = build(Path(tmp), args.generate)
        result = dict(kernel=meta, panels={})
        for name in PANELS:
            panel = test(Window, f, name)
            result["panels"][name] = panel
            print(name, panel, flush=True)
        artifact = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
        if args.generate:
            (HERE / "equal.json").write_bytes(artifact)
        assert (HERE / "equal.json").read_bytes() == artifact


if __name__ == "__main__":
    main()
