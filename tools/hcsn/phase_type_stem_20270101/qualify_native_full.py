"""Execute the predeclared finite qualification of the full HIA numeric ABI."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import traceback

import numpy as np
import scipy

from .native_full import NativeFullPhaseStep, SOURCE_FILES, PROTOCOL_SHA256
from .native_full_oracle import host_step, matrix_step
from .native_full_rejections import bits32, rejection_inventory, run_rejections


FIXTURE_SHA256 = "238dbd13f52faa94295f53cbb07bba3754614f5d297903badf8b01ee503ebf4a"
SEQUENCE_SHA256 = "8f6083d0324426c19159dd2b4383b505a83bf6174fa2122b8a27f3391717ac44"
LIMIT, TOLERANCE = 2 ** 53 - 1, 2e-11


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite_cases(parameters):
    pairs = list(itertools.product(range(3), repeat=2))
    rows = []
    for nominal in (1e-6, .001, 1, 1.25, 1e6):
        word = bits32(nominal)
        rate = struct.unpack("<f", struct.pack("<I", word))[0]
        times = {0, 1, LIMIT}
        for threshold in (.5, 1, 2, 4, 8, 16, 32, 40):
            center = math.floor(threshold * 1_000_000 / rate)
            times.update(center + adjustment for adjustment in (-1, 0, 1)
                         if 0 <= center + adjustment <= LIMIT)
        for elapsed in sorted(times):
            rows.append({"name": f"boundary_{len(rows):03d}", "prior": [1., 0., 0., 0.],
                         "parameters": [word] + parameters[1:], "codes": pairs[len(rows) % 9],
                         "elapsed": elapsed, "horizon": elapsed})
    for index, prior in enumerate(([.25] * 4, [0., 1., 0., 0.], [.4, .1, .3, .2])):
        for codes in pairs:
            rows.append({"name": f"prior_{index}_codes_{codes[0]}{codes[1]}", "prior": prior,
                         "parameters": parameters, "codes": codes, "elapsed": 400001, "horizon": 300000})
    lo, hi = bits32(2 ** -24), bits32(1 - 2 ** -24)
    extreme = [parameters[0]] + [lo, lo, hi, hi, hi, hi, lo, lo] * 2
    for elapsed in (1, LIMIT):
        for codes in pairs:
            rows.append({"name": f"extreme_{elapsed}_codes_{codes[0]}{codes[1]}",
                         "prior": [.4, .1, .3, .2], "parameters": extreme, "codes": codes,
                         "elapsed": elapsed, "horizon": 300000})
    return rows


def flat(value):
    return tuple(float(x) for x in value[0]) + (float(value[1]),) + tuple(float(x) for x in value[2])


def evaluate(kernel, row, expected=None):
    args = (row["prior"], row["parameters"], row["codes"], row["elapsed"], row["horizon"])
    result = kernel.step(*args)
    actual = flat((result.posterior, result.evidence, result.forecast))
    oracle = matrix_step(*args)
    reference = flat(oracle)
    host = flat(host_step(*args))
    errors = [abs(left - right) for left, right in zip(actual, reference)]
    bits = lambda values: struct.unpack("<9Q", struct.pack("<9d", *values))
    differences = [index for index, (left, right) in enumerate(zip(bits(actual), bits(host))) if left != right]
    record = dict(row, actual=actual, oracle=reference, oracle_modes=oracle[3],
                  maximum_absolute_error=max(errors), posterior_error=max(errors[:4]),
                  evidence_error=errors[4], forecast_error=max(errors[5:]),
                  host_order_bit_difference_indices=differences,
                  host_order_maximum_error=max(abs(x - y) for x, y in zip(actual, host)))
    if expected is not None:
        record["frozen_sequence_maximum_error"] = max(abs(x - y) for x, y in zip(actual, expected))
    record["passed"] = record["maximum_absolute_error"] <= TOLERANCE
    record["passed"] &= record.get("frozen_sequence_maximum_error", 0) <= TOLERANCE
    return result, record


def run(build, fixture_path, sequence_path, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("qualification output must be a fresh empty directory")
    if digest(fixture_path) != FIXTURE_SHA256 or digest(sequence_path) != SEQUENCE_SHA256:
        raise ValueError("a pinned independent fixture changed")
    fixture = json.loads(Path(fixture_path).read_text())
    sequence = json.loads(Path(sequence_path).read_text())
    parameters = [fixture["rate_bits"]] + list(itertools.chain.from_iterable(
        itertools.chain.from_iterable(fixture["emission_bits"])))
    rows = finite_cases(parameters)
    for source, name in ((fixture_path, "numeric_fixture.json"), (sequence_path, "sequence_fixture.json")):
        (output / name).write_bytes(Path(source).read_bytes())
    inventory = {"positive_cases": rows, "negative_cases": rejection_inventory(parameters),
                 "sequence_events": sequence["events"], "sequence_initial_prior": sequence["initial_prior"],
                 "additional_valid_abi_case": "same_allocation_disjoint"}
    (output / "CASE_INVENTORY.json").write_text(json.dumps(inventory, indent=2) + "\n")
    directory = Path(__file__).parent
    source_names = SOURCE_FILES + ("native_full_oracle.py", "native_full_rejections.py", "qualify_native_full.py")
    frozen = {"schema": "hepta.phase4-full-qualification-freeze.v1",
              "sources": {name: digest(directory / name) for name in source_names},
              "generated_hia": digest(Path(build) / "phase_full_step.hepta"),
              "core": digest(Path(build) / "phase_full_step.core.json"),
              "elf": digest(Path(build) / "phase_full_step.so"),
              "build_receipt": digest(Path(build) / "build.json"),
              "numeric_fixture": FIXTURE_SHA256, "sequence_fixture": SEQUENCE_SHA256,
              "inventory": digest(output / "CASE_INVENTORY.json"),
              "protocol": PROTOCOL_SHA256, "absolute_tolerance": TOLERANCE,
              "candidate_entry_calls_in_this_run_before_freeze": 0}
    (output / "QUALIFICATION_FREEZE.json").write_text(json.dumps(frozen, indent=2) + "\n")
    kernel = NativeFullPhaseStep(build)
    records = []
    started = time.monotonic()
    with (output / "observations.jsonl").open("w") as log:
        def emit(record):
            log.write(json.dumps(record) + "\n")
            log.flush()
        try:
            prior = sequence["initial_prior"]
            for event in sequence["events"]:
                row = {"name": f"sequence_{event['sequence']}", "prior": list(prior),
                       "parameters": parameters, "codes": [value + 1 for value in event["observations"]],
                       "elapsed": event["elapsed_micros"], "horizon": event["forecast_horizon_micros"]}
                expected = flat((event["state_posterior"], event["evidence"], event["forecast_probabilities"]))
                result, record = evaluate(kernel, row, expected)
                emit(record)
                records.append(record)
                if not record["passed"]:
                    raise AssertionError(record)
                prior = result.posterior
            for row in rows:
                _result, record = evaluate(kernel, row)
                emit(record)
                records.append(record)
                if not record["passed"]:
                    raise AssertionError(record)
            abi_records = run_rejections(kernel, parameters, emit)
        except BaseException:
            (output / "RUN_FAILURE.txt").write_text(traceback.format_exc())
            raise
    summary = {"schema": "hepta.phase4-full-qualification.v1", "passed": True,
               "source_runtime_identity": kernel.receipt["source_runtime_identity"],
               "freeze_sha256": digest(output / "QUALIFICATION_FREEZE.json"),
               "positive_numerical_cases": len(records), "abi_domain_cases": len(abi_records),
               "physical_ffi_calls": kernel.physical_calls, "accepted_calls": kernel.accepted_calls,
               "rejected_calls": kernel.rejected_calls, "elapsed_seconds": time.monotonic() - started,
               "maximum_errors": {key: max(row[key] for row in records) for key in
                                  ("posterior_error", "evidence_error", "forecast_error", "host_order_maximum_error")},
               "host_order_bit_differences": sum(len(row["host_order_bit_difference_indices"]) for row in records),
               "analytic_uniform_limit_oracle_uses": sum(mode["method"] == "analytic_uniform_limit"
                                                          for row in records for mode in row["oracle_modes"]),
               "environment": {"python": sys.version, "platform": platform.platform(),
                               "numpy": np.__version__, "scipy": scipy.__version__},
               "claims": {"whole_numeric_step_native": True, "one_ffi_per_step": True,
                          "actual_rust_binary_compared": False, "cross_runtime_bit_equality_proved": False,
                          "old_12k_qualification_inherited": False, "owner_admission": False,
                          "performance_advantage": False, "rsi": False}}
    (output / "RESULTS.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--sequence", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.build, args.fixture, args.sequence, args.output), indent=2))


if __name__ == "__main__":
    main()
