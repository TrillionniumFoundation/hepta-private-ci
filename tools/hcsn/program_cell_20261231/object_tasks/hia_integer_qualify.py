"""Finite independent dense/natively specialized ProgramCell qualification.

This is a new implementation qualification, not a general task benchmark or
a recovery of the historical missing HIA modules. CPU only, no GPU or training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time

from ..numeric import Weights, forward
from .hia_integer import INVALID, NativeIntegerCell, compile_kernel, render_program


SEED = 202701010917


def _states(n):
    if n <= 8:
        return range(1 << n)
    rng = random.Random(SEED + n)
    return sorted({0, (1 << n) - 1, *(1 << j for j in range(n)),
                   *((1 << n) - 1 - (1 << j) for j in range(n)),
                   *(rng.getrandbits(n) for _ in range(128))})


def _bits(mask, n):
    return tuple((mask >> j) & 1 for j in range(n))


def _compare(cell, weights):
    count = 0
    digest = hashlib.sha256()
    for mask in _states(weights.state_width):
        state = _bits(mask, weights.state_width)
        for event in range(weights.event_width):
            expected = forward(weights, state, event)
            observed = cell.forward(weights, state, event)
            if observed != expected:
                raise AssertionError((weights.identity, state, event, expected, observed))
            digest.update(bytes((*observed.state, *observed.output, *observed.guards, *observed.active)))
            count += 1
    return count, digest.hexdigest()


def _random_weights(rng, index):
    n, e, o, r = rng.randint(1, 6), rng.randint(1, 7), rng.randint(1, 5), rng.randint(1, 12)
    if index == 12:
        n, e, o, r = 32, 16, 1, 1
    if index == 13:
        n, e, o, r = 1, 1, 1, 30
    guards, biases = [], []
    for _ in range(r):
        row = [rng.choice((-1, 0, 1)) for _ in range(n)]
        if index == 13:
            row = [0] * n  # all guards match: exercise high trace bits and priority
        selected = rng.randrange(e)
        guards.extend(row + [int(j == selected) for j in range(e)])
        biases.append(-sum(x == 1 for x in row))
    return Weights(n, e, o, r, tuple(rng.randrange(2) for _ in range(n)),
                   tuple(guards), tuple(biases),
                   tuple(rng.choice((-1, 0, 1)) for _ in range(n * r)),
                   tuple(rng.randrange(2) for _ in range(o * r)))


def _expect_refusal(call):
    try:
        call()
    except (ValueError, TypeError):
        return 1
    raise AssertionError("expected refusal did not occur")


def cold(build):
    cell = NativeIntegerCell(build)
    count, digest = _compare(cell, cell.weights)
    imported = any(name == "hepta" or name.startswith("hepta.") for name in sys.modules)
    if imported:
        raise AssertionError("cold runtime unexpectedly imported HIA compiler")
    return {"status": "passed", "comparisons": count, "trace_sha256": digest,
            "native_calls": cell.calls, "compiler_imported": imported}


def qualify(compiler, output, inputs):
    if output.exists():
        raise FileExistsError("qualification output must be fresh")
    output.mkdir(parents=True)
    rng = random.Random(SEED)
    fixtures = [(f"object_{i}", Weights.from_bytes(path.read_bytes())) for i, path in enumerate(inputs)]
    fixtures += [(f"random_{i:02d}", _random_weights(rng, i)) for i in range(14)]
    results = []
    total = 0
    native_invalid = 0
    start = time.perf_counter()
    for name, weights in fixtures:
        build_dir = output / name
        receipt = compile_kernel(weights, compiler, build_dir)
        cell = NativeIntegerCell(build_dir)
        count, digest = _compare(cell, weights)
        total += count
        for state_word, event in [((1 << weights.state_width), 0), (INVALID, 0),
                                  (0, weights.event_width), (0, INVALID), (INVALID, INVALID)]:
            if int(cell.entry(state_word, event)) != INVALID:
                raise AssertionError("native malformed input did not return sentinel")
            native_invalid += 1
        results.append({"name": name, "weights_sha256": weights.identity,
                        "source_sha256": receipt["source_sha256"],
                        "artifact_sha256": receipt["artifact_sha256"],
                        "dimensions": receipt["dimensions"], "comparisons": count,
                        "trace_sha256": digest, "native_calls": cell.calls,
                        "all_states_exhausted": weights.state_width <= 8})
    sequence_count = 0
    cold_results = []
    for name, weights in fixtures[:len(inputs)]:
        cell = NativeIntegerCell(output / name)
        sequence_rng = random.Random(SEED + 991)
        for _ in range(32):
            numeric_state = native_state = weights.initial_state
            for _ in range(128):
                event = sequence_rng.randrange(weights.event_width)
                expected = forward(weights, numeric_state, event)
                observed = cell.forward(weights, native_state, event)
                if observed != expected:
                    raise AssertionError("recurrent sequence mismatch")
                numeric_state, native_state = expected.state, observed.state
                sequence_count += 1
        completed = subprocess.run([sys.executable, "-m", "tools.hcsn.program_cell_20261231.object_tasks.hia_integer_qualify",
                                    "--cold", str(output / name)], check=True, text=True, capture_output=True)
        cold_results.append(json.loads(completed.stdout))
    cell = NativeIntegerCell(output / fixtures[0][0])
    weights = cell.weights
    refusals = 0
    malformed = [([], 0), ([0] * weights.state_width, -1),
                 ([0] * weights.state_width, True), ([True] * weights.state_width, 0),
                 ([2] * weights.state_width, 0), ([0] * weights.state_width, weights.event_width)]
    for state, event in malformed:
        refusals += _expect_refusal(lambda state=state, event=event: cell.forward(weights, state, event))
    # A different valid weight tensor cannot silently reuse a specialized library.
    changed = weights.to_dict()
    changed["output_weights"][0] ^= 1
    other = Weights.from_dict(changed)
    refusals += _expect_refusal(lambda: cell.forward(other, weights.initial_state, 0))
    for name, file_name in [("tampered_source", "program.hepta"), ("tampered_library", "program.so")]:
        target = output / name
        shutil.copytree(output / fixtures[0][0], target)
        file = target / file_name
        raw = bytearray(file.read_bytes())
        raw[-1] ^= 1
        file.write_bytes(raw)
        refusals += _expect_refusal(lambda: NativeIntegerCell(target))
    wide = Weights(32, 1, 32, 1, (0,) * 32, (0,) * 32 + (1,), (0,), (0,) * 32, (0,) * 32)
    refusals += _expect_refusal(lambda: render_program(wide))
    result = {"schema": "hepta.object-task.hia-integer-qualification.v1", "status": "passed",
              "seed": SEED, "kernels_compiled": len(fixtures), "dense_comparisons": total,
              "sequence_transition_comparisons": sequence_count,
              "native_invalid_input_checks": native_invalid,
              "host_identity_or_domain_refusals": refusals,
              "cold_processes": cold_results, "kernels": results,
              "elapsed_seconds": time.perf_counter() - start,
              "limits": ["bounded integer ProgramCell only", "no geometric F32 head",
                         "not a foundation model benchmark", "no backend refinement proof",
                         "no external actions", "no GPU", "no historical native result inherited"]}
    (output / "QUALIFICATION.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--weights", type=Path, nargs="+")
    parser.add_argument("--cold", type=Path)
    args = parser.parse_args()
    if args.cold is not None:
        result = cold(args.cold)
    else:
        if args.compiler is None or args.output is None or not args.weights:
            parser.error("--compiler, --output and --weights are required outside cold mode")
        result = qualify(args.compiler, args.output, args.weights)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
