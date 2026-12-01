"""One bounded public CTMC mechanism experiment; original checkpoints are rejected.

Exact policy enumeration is new scientific arithmetic. It is not described as
zero optimization or as a current Hepta checkpoint repair.
"""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, expected, cap):
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or pin(raw) != expected:
        raise ValueError("whole source/input identity")
    return raw


def save(path, value):
    raw = encoded(value)
    if len(raw) > 1 << 20:
        raise OverflowError("one MiB output bound")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ArithmeticError("whole output readback")
    return pin(raw)


def log2_bounds(work, budget):
    """2*atanh(1/3) with a fixed 64-term exact positive-series remainder."""
    x = Fraction(1, 3)
    lower = Fraction()
    for k in range(64):
        budget()
        lower += 2 * x ** (2 * k + 1) / (2 * k + 1)
        work["log2_enclosure_terms"] = work.get("log2_enclosure_terms", 0) + 1
    tail = 2 * x ** 129 / (129 * (1 - x * x))
    return lower, lower + tail


def numerical_reference(exact, protocol, work, budget, output, stage):
    import numpy as np
    import scipy
    import ctmc_semantics_original as reference
    import independent_oracle as O
    versions = dict(python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__)
    observed = dict(versions=versions, python_executable_sha256=hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest())
    save(output / "NUMERICAL_OBSERVED.json", observed)
    if versions != protocol["reference_versions"]:
        raise ValueError("declared numerical reference versions")
    duration = float.fromhex(protocol["reference_duration_hex"])
    lower, upper = log2_bounds(work, budget)
    dt = Fraction.from_float(duration)
    error = max(abs(dt - lower), abs(dt - upper))
    def decode(rows):
        return [[float(Fraction(int(x["numerator"]), int(x["denominator"]))) for x in row] for row in rows]
    specifications = (("physical", ((-1., 1.), (1., -1.)), exact["physical_transition"]),
                      ("joint", decode(exact["generator"]), exact["transition"]))
    results = []
    for name, generator, desired in specifications:
        budget()
        work["original_reference_transition_pairs_attempted"] = work.get("original_reference_transition_pairs_attempted", 0) + 1
        stage("REFERENCE_" + name.upper() + "_ATTEMPT")
        pade, series, integral, audit = reference.transition_pair(np.asarray(generator), duration, 2e-12)
        work["original_reference_transition_pairs_completed"] = work.get("original_reference_transition_pairs_completed", 0) + 1
        target = np.asarray(decode(desired), dtype=np.float64)
        observed_error = float(np.max(np.abs(pade - target)))
        series_error = float(np.max(np.abs(series - target)))
        result = dict(kind=name, original_audit=audit, pade=pade.tolist(),
                      uniformized=series.tolist(), unused_integral=integral.tolist(),
                      pade_analytic_max=observed_error, uniformized_analytic_max=series_error)
        save(output / ("REFERENCE_" + name + ".json"), result)
        if max(observed_error, series_error) > 2e-12:
            raise ArithmeticError("fixed analytic transition numerical comparison")
        results.append(result)
    budget()
    return dict(**observed,
        duration_hex=duration.hex(), exact_log2_lower=O.pair(lower), exact_log2_upper=O.pair(upper),
        exact_time_error_bound=O.pair(error), exact_transition_time_error_bound=O.pair(2 * error),
        transition_time_bound_reason="Both row generators have infinity norm2 and stochastic exponential; integrate its derivative.",
        comparisons=results, tolerance=2e-12, outward_rounded_floating_arithmetic_certificate=False,
        original_known_answer_checks_called=False,
        reference_scope="Numerical reconciliation only; the policy oracle is exact rational and independent of this output.")


def main():
    started, wall = time.process_time(), time.monotonic()
    protocol_path, expected_sha, inputs_path, output_path = sys.argv[1:]
    raw_protocol = Path(protocol_path).read_bytes()
    if hashlib.sha256(raw_protocol).hexdigest() != expected_sha:
        raise ValueError("whole frozen protocol")
    protocol = json.loads(raw_protocol)
    if protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("DRAFT mechanism study")
    here = Path(__file__).resolve().parent
    for name, expected in protocol["source_files"].items():
        if Path(name).name != name:
            raise ValueError("flat source closure")
        read(here / name, expected, 1 << 18)
    raw_inputs = read(inputs_path, protocol["input_manifest"], 4096)
    if json.loads(raw_inputs) != {"schema": "hepta-first-hit-memory-no-private-inputs-v1"}:
        raise ValueError("only the fixed public mechanism; no private checkpoint or caller data")
    if encoded(json.loads(raw_inputs)) != raw_inputs:
        raise ValueError("canonical fixed input manifest")
    output = Path(output_path); output.mkdir(mode=0o700)
    report = dict(schema="hepta-first-hit-memory-mechanism-owned-result-v1", status="FAILED",
        protocol_sha256=expected_sha, work={}, source_originals_authenticated=True,
        original_checkpoints_read=0, original_H_or_graphs_read=0, new_random_samples=0,
        current_checkpoint_weight_repair_claim=False, production_adoption=False)
    work = report["work"]
    def budget():
        if time.process_time() - started > 5 or time.monotonic() - wall > 8:
            raise TimeoutError("bounded fixed public mechanism body")
    def stage(name):
        with (output / "PROGRESS.jsonl").open("ab") as stream:
            stream.write(encoded(dict(stage=name, work=work))); stream.flush(); os.fsync(stream.fileno())
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (5, 7))
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        if not sys.dont_write_bytecode or sorted(os.sched_getaffinity(0)) != [protocol["affinity_cpu"]]:
            raise ValueError("original owner -B and declared one-CPU affinity required")
        for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            if os.environ.get(variable) != "1":
                raise ValueError("one thread per numerical pool required")
        if os.statvfs(output).f_bavail * os.statvfs(output).f_frsize < protocol["free_bytes_required"]:
            raise OSError("declared free-space gate")
        save(output / "INPUTS.original.json", json.loads(raw_inputs))
        import mechanism
        exact = mechanism.exact_case(work, budget, stage)
        report["exact"] = save(output / "EXACT.json", exact)
        stage("EXACT_MECHANISM_SAVED_BEFORE_NUMERICAL_REFERENCE")
        numeric = numerical_reference(exact, protocol, work, budget, output, stage)
        report["numerical_reference"] = save(output / "NUMERICAL_REFERENCE.json", numeric)
        stage("NUMERICAL_REFERENCE_SAVED")
        for name, expected in protocol["source_files"].items():
            read(here / name, expected, 1 << 18)
        budget()
        report["all_source_bytes_unchanged"] = True
        report["status"] = "COMPLETE"
    except BaseException as error:
        report["status"] = "FAILED"
        report["error"] = dict(type=type(error).__name__, message=str(error))
    finally:
        report["body_cpu_seconds"] = time.process_time() - started
        report["body_wall_seconds"] = time.monotonic() - wall
        report["final_write_and_interpreter_tail_unmeasured"] = True
        if report["body_cpu_seconds"] > 5 or report["body_wall_seconds"] > 8:
            report["status"] = "FAILED"
        save(output / "RESULT.json", report)
        print(json.dumps(dict(status=report["status"], work=work), sort_keys=True), flush=True)
    return 0 if report["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
