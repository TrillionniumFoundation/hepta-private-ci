"""Run real HIA machine code against an independently expressed action contract."""

import argparse
import hashlib
import itertools
import json
import random
import subprocess
import time
from pathlib import Path

import hepta
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine
from hia_order import DENY, LIMIT, OFFSET, Order, quantize, reference

COMPILER = "efc25976cddc127aca6ec763aea404a723adc7e1"


def build(output):
    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("different compiler")
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "--quiet",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        cwd=checkout,
        check=True,
    )
    source = Path(__file__).with_name("order.hia").read_bytes()
    program = assemble_program(source)
    image = emit_program_machine(program)
    if image.exports != ("order",) or output.exists():
        raise ValueError("entry or output")
    info = compile_program_machine(image, program=program, output=output, linker="ld")
    if not info["ok"]:
        raise RuntimeError("build failed")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    gate = Order(output, digest)
    counts = {}
    words = [0, 1, OFFSET - 1, OFFSET, OFFSET + 1, LIMIT - 1, LIMIT]
    for args in itertools.product(
        words, words, words, [0, 1, 2, 3, 4, 255], [0, 1, 2, 3, 4, 255], [0, 1, 2, 255]
    ):
        actual = gate(*args)
        if actual != reference(*args):
            raise ArithmeticError("boundary mismatch")
        counts[str(actual)] = counts.get(str(actual), 0) + 1
    rng = random.Random(231232)
    cases = []
    for _ in range(65536):
        held = rng.randrange(4)
        cases.append(tuple(rng.getrandbits(32) for _ in range(3)) + (held, 3 - held, 1))
    start = time.perf_counter_ns()
    result = [gate(*row) for row in cases]
    dt = time.perf_counter_ns() - start
    start = time.perf_counter_ns()
    baseline = [reference(*row) for row in cases]
    rt = time.perf_counter_ns() - start
    if result != baseline or DENY in result:
        raise ArithmeticError("random mismatch")
    invalid = [256.0, float("nan"), float("inf"), -257.0, True]
    for x in invalid:
        try:
            quantize(x)
        except ValueError:
            continue
        raise AssertionError("invalid float accepted")
    for invalid in [
        (-1, 0, 0, 0, 3, 1),
        (0, 0, LIMIT + 1, 0, 3, 1),
        (0, 0, 0, 256, 0, 1),
        (0, 0, 0, 0, True, 1),
    ]:
        try:
            gate(*invalid)
        except ValueError:
            continue
        raise AssertionError("wire overflow")
    return {
        "compiler": COMPILER,
        "profile": image.profile,
        "implementation": image.implementation_sha256,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "object_sha256": image.sha256,
        "shared_sha256": digest,
        "bytes": output.stat().st_size,
        "boundary_results": counts,
        "random_cases": len(cases),
        "native_checked_python_ns": dt,
        "reference_ns": rt,
        "invalid_numbers_rejected": 5,
        "invalid_wire_rejected": 4,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    result = build(args.output)
    with args.report.open("x") as f:
        print(json.dumps(result, indent=2), file=f)
    print(result["boundary_results"], result["random_cases"])
