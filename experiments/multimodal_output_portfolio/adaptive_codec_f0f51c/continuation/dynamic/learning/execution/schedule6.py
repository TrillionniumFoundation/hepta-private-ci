"""Native categorical controller supporting the full six-ticket support theorem."""

import argparse
import hashlib
import itertools
import json
import os
import struct
import subprocess
from pathlib import Path

import allocation as a
import dispatcher as dp
import empirical as e
import hepta
import optimum as op
import reservation as pr
import select_portfolio as select
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

HERE = Path(__file__).resolve().parent
NATIVE = HERE / "six_v1.json"
SIZE = 720
BOUND = 6


def build(dest):
    checkout = Path(hepta.__file__).resolve().parents[1]
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
    ).strip()
    if head != dp.VERSION or dest.exists():
        raise ValueError("compiler or destination")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "--exit-code",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        cwd=checkout,
        check=True,
    )
    src = HERE / "six.hia"
    obj = assemble_program(src.read_bytes())
    image = emit_program_machine(obj, foreign_buffer_exports=(("dispatch", SIZE),))
    if (
        image.exports != ("dispatch",)
        or not compile_program_machine(image, program=obj, output=dest, linker="ld")[
            "ok"
        ]
    ):
        raise ValueError("HIA image")
    return {
        "compiler": head,
        "profile": image.profile,
        "source": e.digest(src),
        "machine": image.sha256,
        "text": len(image.text_bytes),
        "library": e.digest(dest),
    }


def rows(spec):
    return tuple(
        tuple((pr.parse(p), n) for p, n in x["policy"]) for x in spec["choice"]["roots"]
    )


def encode(plan):
    if len(plan) != 4:
        raise ValueError("root count")
    buf = bytearray()
    for items in plan:
        if not 1 <= len(items) <= BOUND or len({p for p, n in items}) != len(items):
            raise ValueError("support")
        if sum(n for _, n in items) != op.TICK or any(
            type(n) is not int or n <= 0 for _, n in items
        ):
            raise ValueError("allocation")
        if sum(n * pr.valid("joint", p) for p, n in items) > op.TICK * a.LIMIT:
            raise ValueError("reservation")
        threshold = 0
        for (mode, tree), n in items:
            threshold += n
            buf += struct.pack("<QB", threshold, pr.MODES.index(mode))
            buf += dp.node_table(tree)
        buf += (bytes(8) + b"\xff" * 22) * (BOUND - len(items))
    if len(buf) != SIZE:
        raise ArithmeticError("compiled table")
    return bytes(buf)


def read(code):
    if not 0 <= code < 1024 * BOUND:
        raise ValueError("invalid history")
    return code >> 10, pr.MODES[(code >> 8) & 3], code & 255


def expected(row, ticket, slot):
    if ticket < op.TICK:
        end = 0
        for i, (_, count) in enumerate(row):
            end += count
            if ticket < end:
                break
    else:
        i = ticket - op.TICK
    if i >= len(row):
        return dp.BAD
    (mode, t), _ = row[i]
    route = []
    while slot:
        slot, msg = divmod(slot - 1, 4)
        route.append(msg)
    for msg in reversed(route):
        if len(t) == 1:
            return dp.BAD
        if msg == 0:
            t = (t[2],)
        elif msg == 1 and not t[1]:
            t = t[3]
        elif msg in (2, 3) and t[1]:
            t = t[1 + msg]
        else:
            return dp.BAD
    code = t[0] if len(t) == 1 else 198 + 2 * t[0] + int(t[1])
    return code + 256 * pr.MODES.index(mode) + 1024 * i


def synthetic():
    choices = (
        ("Z", (0,)),
        ("E", (0,)),
        ("E", (1, False, 0, (3,))),
        ("L", (2, False, 0, (12,))),
        ("E", (2, True, 0, (1, True, 20, (90,), (45,)), (1, False, 12, (45,)))),
        ("Z", (1, False, 0, (3,))),
    )
    data = []
    for n in (1, 4, 5, 6):
        counts = [op.TICK - n + 1] + [1] * (n - 1)
        data.append(tuple(zip(choices[:n], counts, strict=True)))
    return tuple(data)


def check(fn):
    docs = select.verified()["models"]
    profiles = {k: rows(spec) for k, spec in docs.items()}
    profiles["synthetic"] = synthetic()
    widths = []
    hashes = {}
    comparisons = rejections = 0
    for key, plan in profiles.items():
        table = encode(plan)
        hashes[key] = hashlib.sha256(table).hexdigest()
        for b, row in enumerate(plan):
            widths.append(len(row))
            boundaries = list(itertools.accumulate(n for _, n in row))
            ticks = {0, op.TICK - 1, *range(op.TICK, op.TICK + BOUND)}
            for n in boundaries:
                ticks.update((n - 1, n))
            for t in sorted(ticks):
                for s in range(21):
                    value = dp.call(fn, table, b, t, s)
                    target = expected(row, t, s)
                    if value != target:
                        raise ArithmeticError((key, b, t, s, value, target))
                    comparisons += 1
                    rejections += int(target == dp.BAD)
    damaged = bytearray(table)
    damaged[180 + 30 : 180 + 38] = damaged[180:188]
    errors = [
        (table, 4, 0, 0),
        (table, 0, 0, 21),
        (table, 0, op.TICK + BOUND, 0),
        (bytes(SIZE), 0, 0, 0),
        (b"\xff" * SIZE, 0, 0, 0),
        (table[:-1], 0, 0, 0),
        (bytes(damaged), 1, op.TICK + 1, 0),
    ]
    if (
        any(dp.call(fn, *args) != dp.BAD for args in errors)
        or dp.call(fn, table + b"0", 0, 0, 0) != 1 << 32
    ):
        raise ArithmeticError("invalid table or host extent")
    if set(widths) != set(range(1, BOUND + 1)):
        raise ArithmeticError("width coverage")
    return {
        "headers": hashes,
        "widths": {str(k): widths.count(k) for k in range(1, 7)},
        "comparisons": comparisons,
        "rejections": rejections,
        "guards": len(errors) + 1,
    }


def source():
    return {
        p.name: e.digest(p)
        for p in [Path(__file__), HERE / "six.hia", select.LOCK, Path(dp.__file__)]
    }


def opened(library):
    record = json.loads(NATIVE.read_text())
    if record["sources"] != source():
        raise ValueError("different program")
    return dp.bind(library, record["image"]["library"]), record["verified"]["headers"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("library", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    image = build(args.library)
    result = check(dp.bind(args.library, image["library"]))
    with NATIVE.open("x") as f:
        print(
            json.dumps(
                {"sources": source(), "image": image, "verified": result},
                indent=2,
                sort_keys=True,
            ),
            file=f,
        )
    print(image["text"], result["widths"], result["comparisons"], result["rejections"])
