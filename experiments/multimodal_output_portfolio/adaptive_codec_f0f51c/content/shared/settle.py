"""Compile and check the shared output portfolio account directly in HIA."""

import argparse
import ctypes
import hashlib
import itertools
import json
import random
import subprocess
from pathlib import Path


class Settle:
    def __init__(self, path, digest):
        resolved = Path(path).resolve(strict=True)
        if hashlib.sha256(resolved.read_bytes()).hexdigest() != digest:
            raise ValueError("image digest")
        self.lib = ctypes.CDLL(str(resolved))
        self.run = self.lib.settle
        self.run.argtypes = [ctypes.c_uint8] * 6
        self.run.restype = ctypes.c_uint8

    def __call__(self, mask, budget, sources):
        fields = (mask, budget, *sources)
        if len(fields) != 6 or any(
            type(i) is not int or not 0 <= i <= 255 for i in fields
        ):
            raise ValueError("wire range")
        return self.run(*fields)


def reference(mask, budget, src):
    if (
        mask not in range(4)
        or budget not in (5, 6, 8, 10)
        or any(v not in (0, 1, 2) or (v & mask) != v for v in src)
    ):
        return 255
    charge = 2 * mask + sum(u != 0 for u in src)
    return charge if charge <= budget else 255


def build(output):
    import hepta
    from build_order import COMPILER
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("wrong compiler")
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
    source = Path(__file__).with_name("settle.hia").read_bytes()
    program = assemble_program(source)
    image = emit_program_machine(program)
    if image.exports != ("settle",) or output.exists():
        raise ValueError("new image")
    if not compile_program_machine(image, program=program, output=output, linker="ld")[
        "ok"
    ]:
        raise ValueError("build")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    gate = Settle(output, digest)
    counts = {}

    def check(mask, budget, src):
        charge = gate(mask, budget, src)
        if charge != reference(mask, budget, src):
            raise ArithmeticError((mask, budget, src, charge))
        counts[charge] = counts.get(charge, 0) + 1

    for m, b in itertools.product(
        (0, 1, 2, 3, 4, 255), (0, 1, 4, 5, 6, 7, 8, 9, 10, 11, 255)
    ):
        for digits in itertools.product((0, 1, 2, 3, 255), repeat=4):
            check(m, b, digits)
    r = random.Random(281163)
    for _ in range(65536):
        digits = [r.randrange(3) for _ in range(4)]
        x = [r.randrange(4), r.choice([5, 6, 8, 10]), *digits]
        x[r.randrange(6)] = r.randrange(256)
        check(x[0], x[1], x[2:])
    return {
        "compiler": COMPILER,
        "implementation": image.implementation_sha256,
        "profile": image.profile,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "object_sha256": image.sha256,
        "shared_sha256": digest,
        "bytes": output.stat().st_size,
        "counts": counts,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("report", type=Path)
    a = p.parse_args()
    r = build(a.output)
    print(r)
    with a.report.open("x") as f:
        print(json.dumps(r, indent=2), file=f)
