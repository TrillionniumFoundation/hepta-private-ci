"""Assemble and qualify a deterministic HIA dispatcher for a dyadic private lottery."""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path

import lower
import numpy as np
from emit import compile_hia
from select_rule import save, sha

from market_joint import TASKS, UNIT, decode, record, reference

DENY = 255
WORD = ctypes.c_uint64
MAX = (1 << 64) - 1


def ranges(rows, task):
    if task == "REF":
        if rows != record(reference()):
            raise ValueError("reference")
        task = "R"
    alloc = decode(rows, task)
    if rows != record(alloc) or len(rows) >= DENY:
        raise ValueError("canonical lottery")
    cdf = [0] * 4
    segments = []
    for index, (asset, w) in enumerate(alloc.items()):
        b = asset.root
        lo = cdf[b]
        cdf[b] += w
        segments.append((index, b, lo, cdf[b]))
    if cdf != [UNIT] * 4:
        raise ValueError("incomplete draw")
    return list(alloc), segments


def bind(rows):
    return hashlib.sha256(
        json.dumps(
            rows, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def source(segments):
    constants = sorted({DENY, *(v for i, b, lo, hi in segments for v in (i, b, hi))})
    lines = [
        "hia-asm.v2 hepta.hia.program.v8 ndu_lottery",
        "fn choose(root:u64,ticket:u64) -> (u64) effects(trap) entry(entry)",
        "block entry(*)",
        *(f"  k{k}:u64 = const {k}" for k in constants),
    ]
    prev = f"k{DENY}"
    for i, b, _, hi in reversed(segments):
        lines.extend(
            [
                f"  hit{i}:bool = compare.lt(ticket,k{hi})",
                f"  test{i}:bool = compare.eq(root,k{b})",
                f"  v{i}:u64 = select(hit{i},k{i},{prev})",
                f"  a{i}:u64 = select(test{i},v{i},{prev})",
            ]
        )
        prev = f"a{i}"
    lines.extend([f"  ret({prev})", "end"])
    return ("\n".join(lines) + "\n").encode()


def get_op(path):
    library = ctypes.CDLL(str(path.resolve()))
    f = library.choose
    f.argtypes = [WORD, WORD]
    f.restype = WORD
    return f


def probe(f, segments):
    rng = np.random.default_rng(382614)
    probe = {0, 1, UNIT - 1, UNIT, UNIT + 1, (1 << 63) - 1, 1 << 63, MAX}
    for _, _, lo, hi in segments:
        probe.update((lo, (lo + hi) // 2, hi - 1, hi))
    probe.update(map(int, rng.integers(0, UNIT, size=128)))
    count = hit = 0
    for b in (0, 1, 2, 3, 4, 255, UNIT, 1 << 63, MAX):
        for t in sorted(probe):
            expected = next(
                (i for i, j, lo, hi in segments if j == b and lo <= t < hi), DENY
            )
            check = f(b, t)
            if check != expected:
                raise ArithmeticError((b, t, expected, check))
            count += 1
            hit += int(check != DENY)
    return {"valid": hit, "rejected": count - hit, "distinct_draws": len(probe)}


def build(folder, name, rows, task):
    _, segments = ranges(rows, task)
    text = source(segments)
    code = folder / (name + ".hia")
    binary = folder / (name + ".so")
    with code.open("xb") as f:
        f.write(text)
    result = compile_hia(text, binary, ("choose",))
    result["source"] = sha(code)
    result.update(probe(get_op(binary), segments))
    result["assets"] = len(rows)
    result["mapping"] = bind(rows)
    return result


class Dispatcher:
    def __init__(self, folder, name, rows, task, receipt):
        self.assets, self.segments = ranges(rows, task)
        binary = folder / (name + ".so")
        if (
            bind(rows) != receipt["mapping"]
            or sha(binary) != receipt["shared"]
            or hashlib.sha256(source(self.segments)).hexdigest() != receipt["source"]
        ):
            raise ValueError("unbound dispatcher")
        self.call = get_op(binary)

    def choose(self, b, ticket):
        if (
            type(b) is not int
            or type(ticket) is not int
            or not 0 <= b < 4
            or not 0 <= ticket < UNIT
        ):
            raise ValueError("invalid input")
        k = self.call(b, ticket)
        if k >= len(self.segments):
            raise ValueError("rejection")
        _, j, lo, hi = self.segments[k]
        if j != b or not lo <= ticket < hi:
            raise ArithmeticError("wrong assignment")
        return k, self.assets[k]


def run(lock, folder):
    data = json.loads(lock.read_bytes())
    folder.mkdir(parents=True, mode=0o700)
    result = {
        "compiler": lower.check_toolchain(),
        "source": sha(Path(__file__)),
        "lock": sha(lock),
        "programs": {},
    }
    for name, rules in sorted(data["models"].items()):
        if set(rules["plans"]) != set(TASKS):
            raise ValueError("wrong deployment")
        for task, spec in sorted(rules["plans"].items()):
            label = name + "-" + task
            result["programs"][label] = build(folder, label, spec["lottery"], task)
            print(label, len(spec["lottery"]), flush=True)
    result["programs"]["reference"] = build(
        folder, "reference", record(reference()), "REF"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("lock", "folder", "out"):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    save(args.out, run(args.lock, args.folder))
