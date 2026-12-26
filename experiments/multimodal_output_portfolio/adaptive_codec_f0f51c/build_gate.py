"""Use the Hepta compiler checkout on PYTHONPATH, then execute the actual ELF."""

import argparse
import hashlib
import itertools
import json
import platform
import random
import subprocess
import time
from pathlib import Path

import hepta
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

from hia_gate import MAX, ONE, Gate, reference

COMPILER = "efc25976cddc127aca6ec763aea404a723adc7e1"


def main(output, report):
    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("unexpected compiler")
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
    source = Path(__file__).with_name("admission.hia").read_bytes()
    program = assemble_program(source)
    image = emit_program_machine(program)
    if image.exports != ("choose",):
        raise ValueError("unexpected ABI")
    info = compile_program_machine(image, program=program, output=output, linker="ld")
    if not info["ok"]:
        raise RuntimeError("build failed")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    gate = Gate(output, digest)
    words = [0, 1, 2, ONE // 8 - 1, ONE // 8, ONE // 8 + 1, ONE - 1, ONE, MAX - 1, MAX]
    counts = [0, 0, 0]
    for args in itertools.product(words, words, words, words, words, [0, 1, 2, 255]):
        y = gate(*args)
        if y != reference(*args):
            raise ArithmeticError("boundary mismatch")
        counts[y] += 1
    rng = random.Random(39017)
    cases = [tuple(rng.getrandbits(32) for _ in range(5)) + (1,) for _ in range(65536)]
    expected = [reference(*row) for row in cases]
    start = time.perf_counter_ns()
    actual = [gate(*row) for row in cases]
    elapsed = time.perf_counter_ns() - start
    if actual != expected:
        raise ArithmeticError("random mismatch")
    start = time.perf_counter_ns()
    python_result = [reference(*row) for row in cases]
    cost = time.perf_counter_ns() - start
    if actual != python_result:
        raise ArithmeticError("repeat mismatch")
    invalid = [
        (-1, 0, 0, 0, 0, 1),
        (True, 0, 0, 0, 0, 1),
        (1, 0, MAX + 1, 0, 0, 1),
        (1, 1, 1, 1, 1, 256),
    ]
    for row in invalid:
        try:
            gate(*row)
        except ValueError:
            continue
        raise AssertionError("wire overflow")
    results = {
        "compiler": COMPILER,
        "profile": image.profile,
        "implementation": image.implementation_sha256,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "object_sha256": image.sha256,
        "shared_sha256": digest,
        "platform": platform.machine(),
        "bytes": output.stat().st_size,
        "boundary_counts": counts,
        "random_comparisons": len(cases),
        "invalid_wire_rejections": len(invalid),
        "native_checked_python_calls_ns": elapsed,
        "python_reference_calls_ns": cost,
    }
    with report.open("x") as f:
        json.dump(results, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    main(args.image, args.report)
