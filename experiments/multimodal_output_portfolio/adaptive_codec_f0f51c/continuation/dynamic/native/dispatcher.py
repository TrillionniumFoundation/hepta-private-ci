"""Compile the native dispatcher, lower frozen causal trees, check every message history."""

import argparse
import ctypes
import hashlib
import json
import os
import struct
import subprocess
from pathlib import Path

import empirical as emp
import freeze
import hepta
import optimum as op
import reservation as pr
import reserve_policy as rp
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

HERE = Path(__file__).resolve().parent
VERSION = "efc25976cddc127aca6ec763aea404a723adc7e1"
NATIVE = HERE / "dispatch_v1.json"
BAD = 65535
SIZE = 208
CONTROL = 200


def distributions(primary, frontier):
    for seed in emp.SEEDS:
        for rate in pr.PRICES:
            for arm in pr.ARMS:
                rows = []
                for b in range(4):
                    tag = f"{seed}-{rate}-{b}-{arm}"
                    rows.append(op.decode(arm, primary[tag]["policy"]))
                yield (seed, rate, arm, 51), rows
            for capacity in freeze.SAMPLES:
                for arm in ("joint", "naive"):
                    rows = []
                    for b in range(4):
                        tag = f"{seed}-{rate}-{b}-{arm}"
                        row = frontier[tag]["deployed"][str(capacity)]
                        rows.append(tuple((pr.parse(s), n) for s, n in row["policy"]))
                    yield (seed, rate, arm, capacity), rows


def node_table(tree):
    cells = bytearray([255] * 21)

    def visit(t, i):
        if cells[i] != 255:
            raise ValueError("history overlap")
        if len(t) == 1:
            cells[i] = t[0]
            return
        g, read, backup, *kids = t
        cells[i] = CONTROL + 2 * (g - 1) + int(read)
        visit((backup,), 4 * i + 1)
        for bit, next_t in enumerate(kids):
            visit(next_t, 4 * i + 2 + int(read) + bit)

    visit(tree, 0)
    return cells


def encode(key, rows):
    _, _, arm, c = key
    if len(rows) != 4:
        raise ValueError("root count")
    data = bytearray()
    for row in rows:
        if (
            not 1 <= len(row) <= 2
            or any(t <= 0 for _, t in row)
            or sum(t for _, t in row) != op.TICK
            or sum(pr.valid(arm, p) * t for p, t in row) > op.TICK * c
        ):
            raise ValueError("capacity or control width")
        data += struct.pack("<Q", row[0][1])
        for (mode, tree), _ in row:
            data.append(pr.MODES.index(mode))
            data += node_table(tree)
        if len(row) == 1:
            data += bytes([255] * 22)
    if len(data) != SIZE:
        raise ArithmeticError("encoding")
    return bytes(data)


def build(dest):
    checkout = Path(hepta.__file__).resolve().parents[1]
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
    ).strip()
    if head != VERSION or dest.exists():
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
    src = HERE / "dispatch.hia"
    obj = assemble_program(src.read_bytes())
    image = emit_program_machine(obj, foreign_buffer_exports=(("dispatch", SIZE),))
    if (
        image.exports != ("dispatch",)
        or not compile_program_machine(image, program=obj, output=dest, linker="ld")[
            "ok"
        ]
    ):
        raise ValueError("machine")
    return {
        "compiler": head,
        "profile": image.profile,
        "source": emp.digest(src),
        "machine": image.sha256,
        "text": len(image.text_bytes),
        "library": emp.digest(dest),
    }


def bind(library, sha):
    if emp.digest(library) != sha:
        raise ValueError("wrong library")
    run = ctypes.CDLL(str(library.resolve())).dispatch
    run.argtypes = [
        ctypes.c_char_p,
        ctypes.c_uint64,
        ctypes.c_uint32,
        ctypes.c_uint64,
        ctypes.c_uint32,
    ]
    run.restype = ctypes.c_uint64
    return run


def call(run, data, b, ticket, slot):
    if (
        type(data) is not bytes
        or type(b) is not int
        or type(ticket) is not int
        or type(slot) is not int
        or not 0 <= b < 2**32
        or not 0 <= ticket < 2**64
        or not 0 <= slot < 2**32
    ):
        raise ValueError("host domain")
    return run(data, len(data), b, ticket, slot)


def decode(code):
    if not 0 <= code < 2048:
        raise ValueError("invalid dispatch")
    return code >> 10, pr.MODES[(code >> 8) & 3], code & 255


def expected(row, ticket, slot):
    idx = int(ticket >= row[0][1]) if ticket < op.TICK else ticket - op.TICK
    if idx >= len(row):
        return BAD
    (mode, t), _ = row[idx]
    messages = []
    while slot:
        slot, m = divmod(slot - 1, 4)
        messages.append(m)
    for v in reversed(messages):
        if len(t) == 1:
            return BAD
        if v == 0:
            t = (t[2],)
        elif t[1] and v >= 2:
            t = t[v + 1]
        elif not t[1] and v == 1:
            t = t[3]
        else:
            return BAD
    code = t[0] if len(t) == 1 else 198 + 2 * t[0] + int(t[1])
    return code + 256 * pr.MODES.index(mode) + 1024 * idx


def check(run):
    rows = rp.verify_lock()["records"]
    higher = freeze.verified()["records"]
    seen = set()
    tables = {}
    total = bad = 0
    for key, plan in distributions(rows, higher):
        data = encode(key, plan)
        digest = hashlib.sha256(data).hexdigest()
        tables["-".join(map(str, key))] = digest
        seen.add(digest)
        for b, choice in enumerate(plan):
            threshold = choice[0][1]
            for t in sorted(
                {0, threshold - 1, threshold, op.TICK - 1, op.TICK, op.TICK + 1}
            ):
                for slot in range(21):
                    ref = expected(choice, t, slot)
                    if call(run, data, b, t, slot) != ref:
                        raise ArithmeticError((key, b, t, slot))
                    total += 1
                    bad += int(ref == BAD)
    if len(tables) != 162:
        raise ArithmeticError("profile count")
    errors = [
        (data[:207], 0, 0, 0),
        (data, 4, 0, 0),
        (data, 0, 0, 21),
        (data, 0, op.TICK + 2, 0),
        (bytes(SIZE), 0, 0, 0),
        (bytes([255]) * SIZE, 0, 0, 0),
    ]
    for params in errors:
        if call(run, *params) != BAD:
            raise ArithmeticError("bad acceptance")
    if call(run, data + bytes(1), 0, 0, 0) != (1 << 32):
        raise ArithmeticError("extent status")
    return {
        "profiles": tables,
        "tables": len(seen),
        "comparisons": total,
        "rejections": bad,
        "additional": len(errors) + 1,
    }


def opened(library):
    record = json.loads(NATIVE.read_text())
    if (
        record["source"] != emp.digest(Path(__file__))
        or record["artifact"]["source"] != emp.digest(HERE / "dispatch.hia")
        or record["main"] != emp.digest(rp.LOCK)
        or record["frontier"] != emp.digest(freeze.LOCK)
    ):
        raise ValueError("unmatched contract")
    return bind(library, record["artifact"]["library"]), record["check"]["profiles"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    a = parser.parse_args()
    os.umask(0o077)
    image = build(a.destination)
    result = check(bind(a.destination, image["library"]))
    doc = {
        "source": emp.digest(Path(__file__)),
        "main": emp.digest(rp.LOCK),
        "frontier": emp.digest(freeze.LOCK),
        "artifact": image,
        "check": result,
    }
    with NATIVE.open("x") as fp:
        print(json.dumps(doc, sort_keys=True, indent=2), file=fp)
    print(image, {k: v for k, v in result.items() if k != "profiles"})
