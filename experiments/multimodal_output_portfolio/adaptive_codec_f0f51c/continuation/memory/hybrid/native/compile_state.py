"""Verify HIA, build one byte-loan export, and compare exact packets on independent inputs."""

import argparse
import ctypes
import hashlib
import json
import os
import subprocess
from pathlib import Path

import hepta
import numpy as np
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

HERE = Path(__file__).resolve().parent
VER = "efc25976cddc127aca6ec763aea404a723adc7e1"
SIZE = 15568
POINTER = ctypes.POINTER(ctypes.c_ubyte)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def build(output):
    checkout = Path(hepta.__file__).resolve().parents[1]
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
    ).strip()
    if head != VER or output.exists():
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
    source = HERE / "state.hia"
    program = assemble_program(source.read_bytes())
    image = emit_program_machine(
        program, foreign_buffer_exports=(("make_state", SIZE),)
    )
    if (
        image.exports != ("make_state",)
        or not compile_program_machine(
            image, program=program, output=output, linker="ld"
        )["ok"]
    ):
        raise ValueError("machine image")
    return {
        "compiler": head,
        "profile": image.profile,
        "object": image.sha256,
        "text": len(image.text_bytes),
        "source": sha(source),
        "library": sha(output),
    }


def load(lib, tag):
    if sha(lib) != tag:
        raise ValueError("changed library")
    fn = ctypes.CDLL(str(lib.resolve())).make_state
    fn.argtypes = [POINTER, ctypes.c_uint64, POINTER, ctypes.c_uint64]
    fn.restype = ctypes.c_uint64
    return fn


def invoke(fn, data, size=64):
    if type(data) is not bytes or not len(data) or not 1 <= size <= 65:
        raise ValueError("bad input")
    source = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    output = (ctypes.c_ubyte * size)(*([0x5A] * size))
    status = fn(source, len(data), output, size)
    if status and bytes(output) != bytes([0x5A] * size):
        raise ArithmeticError("output changed on refusal")
    return status, bytes(output)


def exercise(fn):
    rng = np.random.default_rng(559621)
    tally = [0] * 4
    ties = 0
    stream = hashlib.sha256()
    for t in range(1032):
        x = rng.integers(0, 256, size=(5, 3072), dtype="u1")
        if t < 4:
            x.fill(0)
            x[1:] = 255
            x[t + 1] = 0
        if 4 <= t < 8:
            x[1:] = x[t - 3]
        if 8 <= t < 24:
            x[1:] = 255
            x[0] = 0
            for k in range(4):
                if t & (1 << k):
                    x[1 + k] = 0
        if t >= 24 and t % 2 == 1:
            x[1:] = x[0]
            x[1 + t % 4, -1] ^= 1
        body = bytearray(rng.bytes(16))
        body[1] &= 127
        body[3] &= 127
        if t < 4:
            body[1] = body[3] = 127
        codes = rng.bytes(192)
        raw = x.tobytes() + bytes(body) + codes
        status, actual = invoke(fn, raw)
        costs = np.square(x[1:].astype(np.int64) - x[0]).sum(1)
        j = int(costs.argmin())
        ties += int((costs == costs.min()).sum() > 1)
        tally[j] += 1
        body[1] |= (j & 1) << 7
        body[3] |= (j >> 1) << 7
        target = bytes(body) + codes[48 * j : 48 * j + 48]
        if status or actual != target:
            raise ArithmeticError((t, status))
        stream.update(actual)
    invalid = (
        [(bytes(n), 64, 1) for n in (1, 15360, SIZE - 1)]
        + [(bytes(SIZE), n, 1) for n in (1, 63, 65)]
        + [(bytes(SIZE + 1), 64, 1 << 32)]
    )
    for s in (15361, 15363):
        data = bytearray(SIZE)
        data[s] = 128
        invalid.append((bytes(data), 64, 2))
    for raw, n, reason in invalid:
        if invoke(fn, raw, n)[0] != reason:
            raise ArithmeticError("invalid call accepted")
    return {
        "good": sum(tally),
        "bad": len(invalid),
        "ties": ties,
        "winners": tally,
        "stream": stream.hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    image = build(args.library)
    tests = exercise(load(args.library, image["library"]))
    info = {"artifact": image, "checks": tests, "program": sha(Path(__file__))}
    print(info, flush=True)
    with (HERE / "native_v1.json").open("x") as f:
        print(json.dumps(info, sort_keys=True, indent=2), file=f)
