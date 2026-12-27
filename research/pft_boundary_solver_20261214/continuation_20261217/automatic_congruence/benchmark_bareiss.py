"""Paired construction-plus-verification timing on five pinned archived Grams.

Both producers call the unchanged original-matrix verifier. There is no native
execution, model forward pass, or training-speed measurement in this benchmark.
"""

import argparse
from datetime import datetime, timezone
import gc
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import sys
import time

import automatic_congruence
import bareiss_congruence

BASELINE_SHA256 = "79ef211d5c153235cb2590e8591078690a5a8895eb92c06296bc9d763c394af9"
INPUT_MANIFEST_SHA256 = "2804fae32da5db685e13fd815d251558051445adf5ed5c40a8fd1181cb03010b"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def save(path, value):
    with path.open("x") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def run(inputs, output):
    source_files = {
        "fraction_baseline": Path(automatic_congruence.__file__),
        "bareiss_producer": Path(bareiss_congruence.__file__),
        "benchmark": Path(__file__),
    }
    hashes = {key: sha256(path.read_bytes()).hexdigest() for key, path in source_files.items()}
    if hashes["fraction_baseline"] != BASELINE_SHA256:
        raise ValueError("frozen Fraction baseline changed")
    manifest_bytes = (inputs / "INPUT_MANIFEST.json").read_bytes()
    if sha256(manifest_bytes).hexdigest() != INPUT_MANIFEST_SHA256:
        raise ValueError("unexpected fixture manifest")
    manifest = json.loads(manifest_bytes)
    output.mkdir(parents=True, exist_ok=False)
    cases = {}
    for item in manifest["inputs"]:
        if item["expected_exit"] != 0:
            continue
        request_bytes = (inputs / item["file"]).read_bytes()
        if sha256(request_bytes).hexdigest() != item["sha256"]:
            raise ValueError("fixture bytes changed")
        request = json.loads(request_bytes)
        width = request["contract"]["feature_width"]
        common_bytes = (inputs / f"pythia_width_{width}.provenance.json").read_bytes()
        if sha256(common_bytes).hexdigest() != request["provenance"]["common_sha256"]:
            raise ValueError("provenance record bytes changed")
        common = json.loads(common_bytes)
        diagnosis_bytes = (inputs / f"pythia_width_{width}.reconstructed_diagnosis.json").read_bytes()
        if sha256(diagnosis_bytes).hexdigest() != common["diagnosis_sha256"]:
            raise ValueError("diagnosis bytes changed")
        diagnosis = json.loads(diagnosis_bytes)
        matrix = diagnosis["gram_q48"]
        if [str(value) for row in matrix for value in row] != request["shards"][0]["gram_q48_decimal"]:
            raise ValueError("diagnosis matrix differs from frozen native input")
        cases[width] = (matrix, diagnosis["witness"])

    functions = {"fraction": automatic_congruence.construct,
                 "bareiss": bareiss_congruence.construct_bareiss}
    records = []

    def measure(width, method, phase, repetition):
        matrix, expected = cases[width]
        before = encoded(matrix)
        gc.collect()
        started = time.perf_counter_ns()
        result = functions[method](matrix)
        elapsed = time.perf_counter_ns() - started
        if encoded(matrix) != before:
            raise ArithmeticError("producer mutated its original Gram")
        if not result["status"].startswith("psd_"):
            raise ArithmeticError("expected a PSD proof")
        if result["transform"] != expected["transform"]:
            raise ArithmeticError("primitive C differs from frozen Fraction rows")
        if result["transformed_diagonal"] != expected["transformed_diagonal"]:
            raise ArithmeticError("D differs from frozen Fraction rows")
        proof_sha = sha256(encoded({"C": result["transform"], "D": result["transformed_diagonal"]})).hexdigest()
        record = {
            "feature_width": width, "augmented_dimension": width + 1,
            "method": method, "phase": phase, "repetition": repetition,
            "construction_plus_verification_ns": elapsed,
            "rank": result["rank"], "primitive_C_and_D_equal": True,
            "original_gram_unchanged": True, "proof_sha256": proof_sha,
        }
        if method == "bareiss":
            record.update(exact_divisions_checked=result["exact_divisions_checked"],
                          maximum_construction_integer_bits=result["maximum_construction_integer_bits"],
                          zero_pivots_completed=result["zero_pivots_completed"])
        else:
            record["maximum_reduced_word_bits"] = result["maximum_reduced_word_bits"]
        records.append(record)
        with (output / "measurements.jsonl").open("a") as file:
            file.write(json.dumps(record, sort_keys=True) + "\n")
            file.flush()
        print(json.dumps(record, sort_keys=True), flush=True)

    # All five sizes are qualified against the same independently checked,
    # frozen canonical witness before the repeated timing experiment.
    for width in (1, 4, 16, 32, 64):
        for method in ("fraction", "bareiss"):
            measure(width, method, "five_size_qualification", 0)
    # Strict alternation: F,B,F,B,F,B. No changes to either producer between runs.
    for repetition in range(1, 4):
        for method in ("fraction", "bareiss"):
            measure(64, method, "alternating_dimension65", repetition)
    samples = {
        method: [r["construction_plus_verification_ns"] for r in records
                 if r["phase"] == "alternating_dimension65" and r["method"] == method]
        for method in functions
    }
    medians = {method: statistics.median(values) for method, values in samples.items()}
    hashes_after = {key: sha256(path.read_bytes()).hexdigest() for key, path in source_files.items()}
    if hashes_after != hashes:
        raise ValueError("producer or benchmark source changed during execution")
    summary = {
        "schema": "hepta.pft.bareiss-paired-benchmark.v1",
        "recorded_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "platform": platform.platform(),
        "source_sha256": hashes, "source_bytes_unchanged": True,
        "input_manifest_sha256": INPUT_MANIFEST_SHA256,
        "archived_npz_sha256": manifest["source_npz_sha256"],
        "new_model_forward": False, "native_execution": False,
        "timing_scope": "one producer call, including original-matrix independent C G C^T verification; input I/O, output equality checks, and gc.collect excluded; Python GC otherwise enabled",
        "sequence": "five sizes once each, then dimension65 F,B,F,B,F,B",
        "records": records, "dimension65_samples_ns": samples,
        "dimension65_median_ns": medians,
        "fraction_over_bareiss_median_ratio": medians["fraction"] / medians["bareiss"],
        "limitations": [
            "Three repeated pairs on one archived Gram do not establish a universal speedup.",
            "No native Rust verifier or distributed training implementation changed.",
            "Canonical C/D and their communication bytes are identical; this optimizes producer arithmetic only.",
            "Construction-bit and reduced-Fraction-bit telemetry have different scopes and are not compared as equal metrics.",
        ],
    }
    save(output / "BENCHMARK.json", summary)
    print(json.dumps({"completed": True, "dimension65_median_ns": medians,
                      "fraction_over_bareiss_median_ratio": summary["fraction_over_bareiss_median_ratio"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    run(arguments.inputs, arguments.output)
