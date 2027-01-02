"""Bounded exact qualification of binary64 probability projection."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
ONE_BITS = 0x3FF0000000000000

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"

def write_new(name, value):
    with (ROOT / name).open("x", encoding="utf-8") as f:
        f.write(canonical(value))
        f.flush()
        os.fsync(f.fileno())

def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def oracle(bits):
    return Fraction.from_float(struct.unpack("<d", struct.pack("<Q", bits))[0])

def timeout(_signum, _frame):
    raise TimeoutError("frozen wall alarm")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(60)
    started, cpu_started = time.perf_counter(), time.process_time()
    manifest_path = ROOT / "SOURCE_MANIFEST_R0.json"
    if identity(manifest_path)["sha256"] != args.manifest_sha256:
        raise ValueError("frozen manifest identity")
    manifest = json.loads(manifest_path.read_text())
    names = {"projection.py", "run_qualification.py", "PROOF_ZH.md",
             "PROTOCOL_R0.json", "INPUT_CASES_R0.json", "INPUT_CONSTRUCTION_R0.json",
             "construct_inputs.py"}
    if set(manifest["files"]) != names:
        raise ValueError("exact declared input names")
    before = {name: identity(ROOT / name) for name in sorted(names)}
    if before != manifest["files"]:
        raise ValueError("all frozen inputs")
    cases = json.loads((ROOT / "INPUT_CASES_R0.json").read_text())["cases"]
    if len(cases) != manifest["case_count"] or not 1 <= len(cases) <= 10000:
        raise ValueError("bounded frozen case count")
    write_new("INTENT_R0.json", dict(
        schema="hepta.bernoulli-retention.qualification-intent.r0",
        manifest_sha256=args.manifest_sha256, case_count=len(cases),
        max_projection_calls=2 * len(cases) + 9,
        new_model_HIA_VM_native_owner_calls=0, automatic_retries=0))
    spec = importlib.util.spec_from_file_location("retention_projection_frozen_r0",
                                                ROOT / "projection.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    calls, rejected, maximum = 0, 0, 0
    counts = Counter()
    records_path = ROOT / "RECORDS_R0.jsonl"
    with records_path.open("x", encoding="utf-8") as records:
        for index, case in enumerate(cases):
            if case["id"] != index:
                raise ValueError("contiguous input identity")
            old, raw = int(case["baseline_bits"], 16), int(case["candidate_bits"], 16)
            n, d = case["beta"]
            policy = module.RetentionPolicy(n, d)
            result = module.project_probability(old, raw, policy)
            calls += 1
            p, q, beta = oracle(old), oracle(result.probability_bits), Fraction(n, d)
            lower, upper = beta * p, 1 - beta * (1 - p)
            assert beta * p <= q and beta * (1 - p) <= 1 - q
            assert 0 < result.minimum_bits <= old <= result.maximum_bits < ONE_BITS
            assert oracle(result.minimum_bits) >= lower
            assert oracle(result.minimum_bits - 1) < lower
            assert oracle(result.maximum_bits) <= upper
            assert oracle(result.maximum_bits + 1) > upper
            assert result.baseline_bits == old and result.candidate_bits == raw
            assert (result.beta_numerator, result.beta_denominator) == (n, d)
            assert 0 <= result.endpoint_comparisons <= 124
            if result.minimum_bits <= raw <= result.maximum_bits:
                assert result.probability_bits == raw
                kind = "unchanged"
            elif raw < result.minimum_bits:
                assert result.probability_bits == result.minimum_bits
                kind = "raised"
            else:
                assert result.probability_bits == result.maximum_bits
                kind = "lowered"
            repeat = module.project_probability(old, result.probability_bits, policy)
            calls += 1
            assert repeat == module.Projection(
                old, result.probability_bits, result.probability_bits,
                result.minimum_bits, result.maximum_bits, n, d,
                result.endpoint_comparisons)
            if n == d:
                assert result.probability_bits == old
            counts[kind] += 1
            maximum = max(maximum, result.endpoint_comparisons)
            records.write(canonical(dict(id=index, classification=kind,
                                          result=result.record())))
        records.flush()
        os.fsync(records.fileno())
    good = module.RetentionPolicy(1000, 1001)
    for values in (
        (True, 0, good), (0, 0, good), (ONE_BITS, 0, good),
        (0x3FE0000000000000, True, good), (0x3FE0000000000000, -1, good),
        (0x3FE0000000000000, ONE_BITS + 1, good),
        (0x3FE0000000000000, 0x8000000000000000, good),
        (0x3FE0000000000000, 0x7FF8000000000000, good)):
        calls += 1
        try:
            module.project_probability(*values)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("invalid input accepted")
    for pair in ((0, 1), (1, 0), (2, 1), (True, 2), (1, 1.0),
                 (1, 1 << 32), (-1, 2)):
        try:
            module.RetentionPolicy(*pair)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("invalid policy accepted")
    tampered = module.RetentionPolicy(1, 2)
    object.__setattr__(tampered, "numerator", 0)
    calls += 1
    try:
        module.project_probability(0x3FE0000000000000, 0, tampered)
    except ValueError:
        rejected += 1
    else:
        raise AssertionError("modified policy fields accepted")
    after = {name: identity(ROOT / name) for name in sorted(names)}
    if after != before:
        raise ValueError("inputs changed during actual run")
    result = dict(
        schema="hepta.bernoulli-retention.qualification-result.r0", status="passed",
        input_manifest_sha256=args.manifest_sha256, cases=len(cases),
        projection_calls=calls, negative_controls_rejected=rejected,
        idempotence_checks=len(cases), counts=dict(counts),
        maximum_endpoint_comparisons=maximum,
        all_exact_outcome_floors_and_neighbor_maximality=True,
        input_sources_before_after_equal=True, records=identity(records_path),
        wall_seconds=time.perf_counter() - started,
        process_cpu_seconds=time.process_time() - cpu_started,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        python_version=sys.version.split()[0], model_calls=0, HIA_compile_calls=0,
        VM_calls=0, native_calls=0, owner_adoption=False,
        qualification="finite integer reference and exact probability postcondition only")
    write_new("RESULT_R0.json", result)
    signal.alarm(0)
    print(canonical(result), end="")

if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if not (ROOT / "FAILURE_R0.json").exists():
            write_new("FAILURE_R0.json", dict(status="failed",
                error_type=type(error).__name__, error=str(error),
                model_calls=0, HIA_compile_calls=0, VM_calls=0, native_calls=0))
        raise

