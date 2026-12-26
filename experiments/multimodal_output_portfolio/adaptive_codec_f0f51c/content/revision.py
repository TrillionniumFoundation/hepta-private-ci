"""One revision per paid observation. The host keeps and debits the balance."""

import argparse
import ctypes
import hashlib
import itertools
import json
import random
import subprocess
from pathlib import Path

from hia_order import DENY, LIMIT, OFFSET, quantize


class Revision:
    def __init__(self, path, digest):
        path = Path(path).resolve(strict=True)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("revision image")
        self.image = ctypes.CDLL(str(path))
        self.run = self.image.revise
        self.run.argtypes = [ctypes.c_uint32] * 5 + [ctypes.c_uint8]
        self.run.restype = ctypes.c_uint8

    def __call__(self, words, receipt):
        if (
            len(words) != 5
            or any(type(i) is not int or not 0 <= i <= LIMIT for i in words)
            or type(receipt) is not int
            or not 0 <= receipt <= 255
        ):
            raise ValueError("wire")
        return self.run(*words, receipt)

    def decide(self, logits, grant, balance):
        if (
            type(grant) is not int
            or grant not in (1, 2)
            or type(balance) is not int
            or not 0 <= balance <= 5
        ):
            raise ValueError("account")
        action = self(list(map(quantize, logits)), (grant << 3) | balance)
        if action > 4 or balance + grant * 2 != 5:
            raise ValueError("inconsistent receipt")
        return action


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
        raise ValueError("compiler")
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
    source = Path(__file__).with_name("revise.hia").read_bytes()
    program = assemble_program(source)
    image = emit_program_machine(program)
    if image.exports != ("revise",) or output.exists():
        raise ValueError("image")
    if not compile_program_machine(image, program=program, output=output, linker="ld")[
        "ok"
    ]:
        raise ValueError("build failed")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    module = Revision(output, digest)
    counts = [0] * 5
    invalid = 0

    def check(values, receipt):
        nonlocal invalid
        truth = values.index(max(values)) if receipt in (11, 17) else DENY
        if module(values, receipt) != truth:
            raise ArithmeticError("bad revision")
        if truth == DENY:
            invalid += 1
        else:
            counts[truth] += 1

    for word in itertools.product(
        (0, 1, OFFSET - 1, OFFSET, OFFSET + 1, LIMIT - 1, LIMIT), repeat=5
    ):
        for valid in [11, 17]:
            check(word, valid)
    rng = random.Random(681971)
    for receipt in range(256):
        for _ in range(64):
            check(tuple(rng.getrandbits(32) for _ in range(5)), receipt)
    for _ in range(65536):
        check(tuple(rng.getrandbits(32) for _ in range(5)), rng.choice([11, 17]))
    return {
        "compiler": COMPILER,
        "implementation": image.implementation_sha256,
        "profile": image.profile,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "object_sha256": image.sha256,
        "shared_sha256": digest,
        "bytes": output.stat().st_size,
        "valid_counts": counts,
        "denied": invalid,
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
