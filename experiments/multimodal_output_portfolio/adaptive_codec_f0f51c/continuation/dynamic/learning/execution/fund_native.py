"""Native two-level fractional allocation and declared integer state recovery."""

import argparse
import ctypes
import json
import os
import random
import subprocess
from pathlib import Path

import dispatcher as dp
import empirical as e
import hepta
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

import carry as c

HERE = Path(__file__).resolve().parent
REC = HERE / "advance_v1.json"
SRC = HERE / "advance.hia"
BAD = 2**64 - 1


def source():
    return {
        v.name: e.digest(v)
        for v in (SRC, Path(__file__), HERE / "carry_v1.json", Path(c.__file__))
    }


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
    obj = assemble_program(SRC.read_bytes())
    image = emit_program_machine(obj)
    if (
        image.exports != ("advance",)
        or not compile_program_machine(image, program=obj, output=dest, linker="ld")[
            "ok"
        ]
    ):
        raise ValueError("HIA image")
    return {
        "compiler": head,
        "profile": image.profile,
        "source": e.digest(SRC),
        "machine": image.sha256,
        "text": len(image.text_bytes),
        "library": e.digest(dest),
    }


def install(path, sha):
    if e.digest(path) != sha:
        raise ValueError("advance digest")
    fn = ctypes.CDLL(str(path.resolve())).advance
    fn.argtypes = [ctypes.c_uint32] * 4
    fn.restype = ctypes.c_uint64
    return fn


def open_advance(path):
    spec = json.loads(REC.read_text())
    if spec["sources"] != source():
        raise ValueError("changed controller")
    return install(path, spec["image"]["library"])


def shift(fn, phase, payment):
    p, g = payment.first, payment.second
    if (
        not all(type(k) is int and 0 <= k < c.D for k in (*phase, p, g))
        or len(phase) != 2
    ):
        raise ValueError("u32 state")
    word = fn(*phase, p, g)
    if word == BAD:
        raise ValueError("invalid budget or state")
    r, s = divmod(word, c.D)
    paid = int(r < phase[0])
    twice = int(paid and (g == p or s < phase[1]))
    address = payment.address[paid + twice]
    if address < 0:
        raise ArithmeticError("missing cost level")
    return (r, s), address


def check(fn):
    rng = random.Random(59341)
    total = refused = 0
    for _ in range(18000):
        p = rng.randrange(1, 8 * c.D // 17 + 1)
        g = rng.choice([0, p, rng.randrange(p + 1)])
        payment = c.Payment(p, g, (0, 1, 2))
        phase = (rng.randrange(c.D), rng.randrange(p))
        if 17 * (p + g) > 8 * c.D:
            if fn(*phase, p, g) != BAD:
                raise ArithmeticError("unfunded")
            refused += 1
        else:
            if shift(fn, phase, payment) != payment.step(phase):
                raise ArithmeticError("charge")
            total += 1
    for item in json.loads((HERE / "carry_v1.json").read_text())["classes"]:
        payment = c.Payment(item["first"], item["second"], tuple(item["address"]))
        for phase in ((0, 0), (c.D - 1, payment.first - 1)):
            state = phase
            for count in range(1, 4097):
                advance, selected = shift(fn, state, payment)
                if (advance, selected) != payment.step(
                    state
                ) or advance != payment.totals(count, phase)[0]:
                    raise ArithmeticError("restart or residue error")
                state = advance
                total += 1
    for args in (
        (0, 0, 0, 0),
        (0, 3, 3, 1),
        (0, 0, 1, 2),
        (c.D - 1, c.D - 1, c.D - 1, c.D - 1),
    ):
        if fn(*args) != BAD:
            raise ArithmeticError("bad input")
        refused += 1
    return {"correct": total, "invalid": refused}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    lib = parser.parse_args().library
    os.umask(0o077)
    spec = build(lib)
    tests = check(install(lib, spec["library"]))
    with REC.open("x") as f:
        print(
            json.dumps(
                {"sources": source(), "image": spec, "check": tests},
                indent=2,
                sort_keys=True,
            ),
            file=f,
        )
    print(spec["text"], tests)
