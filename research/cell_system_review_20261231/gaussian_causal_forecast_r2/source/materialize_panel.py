"""Predeclared panel authoring entry. Not run in the source-only task.

Reads four fixed original binary files, builds captured-request variants and
evaluates only the independent Fraction oracle. Never imports Hepta, loads a
library, advances a filter, samples observations, fits or adopts a model.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

import forecast_reference as R

INPUTS = {
    "model.bin": (1712, "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"),
    "native_seed.bin": (17584, "606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5"),
    "native_t1.bin": (17584, "dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea"),
    "native_t64.bin": (17584, "3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273"),
}
STATE = 1744
MODEL = 32
NEGATIVES = (
    ("source_short", "source_short", 0, 0, "original_t1"),
    ("source_long", "source_long", 0, 0, "original_t1"),
    ("output_short", "out", 0, 7, "original_t1"),
    ("output_long", "out", 0, 9, "original_t1"),
    ("nonempty_workspace", "work", 0, 1, "original_t1"),
    ("request_magic", "word", 0, 0, "original_t1"),
    ("request_version", "word", 8, 2, "original_t1"),
    ("request_reserved16", "word", 16, 1, "original_t1"),
    ("request_reserved24", "word", 24, 1, "original_t1"),
    ("model_magic", "word", MODEL, 0, "original_t1"),
    ("model_version", "word", MODEL + 8, 2, "original_t1"),
    ("model_q", "word", MODEL + 16, 32, "original_t1"),
    ("model_horizon", "word", MODEL + 24, 63, "original_t1"),
    ("model_tag_mismatch", "increment", MODEL + 32, 0, "original_t1"),
    ("model_p_boundary", "word", MODEL + 128, 0x3FE0000000000000, "original_t1"),
    ("model_p_complement", "increment", MODEL + 392, 0, "original_t1"),
    ("model_h_complement", "increment", MODEL + 920, 0, "original_t1"),
    ("model_zero_weight", "word", MODEL + 1184, 0, "original_t1"),
    ("state_magic", "word", STATE, 0, "original_t1"),
    ("state_version", "word", STATE + 8, 2, "original_t1"),
    ("state_horizon", "word", STATE + 24, 63, "original_t1"),
    ("state_uncommitted", "word", STATE + 120, 0, "original_t1"),
    ("state_reserved", "word", STATE + 152, 1, "original_t1"),
    ("cursor65", "word", STATE + 16, 65, "original_t1"),
    ("seed_nonempty_history", "word", STATE + 64, 1, "original_seed"),
    ("history_beyond_cursor", "word", STATE + 64, 2, "original_t1"),
    ("mass_negative_zero", "word", STATE + 160, 1 << 63, "original_t1"),
    ("mass_nan", "word", STATE + 160, 0x7FF8000000000001, "original_t1"),
    ("mass_above_one", "word", STATE + 160, R.ONE + 1, "original_t1"),
    ("mass_below_floor", "word", STATE + 160, (945 << 52) - 1, "original_t1"),
    ("retained_evidence_zero", "word", STATE + 128, 0, "original_t1"),
    ("retained_old_forecast_nan", "word", STATE + 136, 0x7FF8000000000001, "original_t1"),
    ("retained_prior_sum_zero", "word", STATE + 144, 0, "original_t1"),
    ("nonnormalized_mass_sum", "word", STATE + 160, R.ONE, "original_t1"),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pinned_inputs(root):
    need(root.is_dir() and not root.is_symlink(), "input directory")
    need({path.name for path in root.iterdir()} == set(INPUTS), "closed four-input namespace")
    result = {}
    for name, (size, sha) in INPUTS.items():
        path = root / name
        need(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
             "input extent/type: " + name)
        with path.open("rb") as stream:
            data = stream.read(size + 1)
        need(len(data) == size and digest(data) == sha, "complete input identity: " + name)
        result[name] = data
    return result


def put_word(data, offset, value):
    need(type(value) is int and 0 <= value < 1 << 64 and 0 <= offset <= len(data) - 8,
         "bounded u64 mutation")
    return data[:offset] + value.to_bytes(8, "little") + data[offset + 8:]


def distinct_cases(inputs):
    model = inputs["model.bin"]
    originals = {
        "original_seed": R.pack_request(model, inputs["native_seed.bin"]),
        "original_t1": R.pack_request(model, inputs["native_t1.bin"]),
        "original_t64": R.pack_request(model, inputs["native_t64.bin"]),
    }
    positives = [(name, source, "original_native_capture") for name, source in originals.items()]
    positives += [
        ("metadata_sequence_max", put_word(originals["original_t1"], STATE + 80, (1 << 64) - 1),
         "synthetic_metadata_only_not_reachable_history_claim"),
        ("t64_history_high_bit", put_word(originals["original_t64"], STATE + 64, (1 << 64) - 1),
         "synthetic_metadata_only_not_reachable_history_claim"),
        ("changed_weight_same_tag", put_word(originals["original_t1"], MODEL + 1184,
                                             R.word(originals["original_t1"], MODEL + 1184) + 1),
         "numeric_binding_counterexample_not_admitted_model"),
    ]
    cases = [{"name": name, "source": source, "out_length": 8, "work_length": 0,
              "core_expected": 0, "classification": scope} for name, source, scope in positives]
    need(len(NEGATIVES) == 34 and len({row[0] for row in NEGATIVES}) == 34, "negative inventory")
    for name, kind, offset, value, base in NEGATIVES:
        source, out_length, work_length = originals[base], 8, 0
        if kind == "source_short":
            source = source[:-1]
        elif kind == "source_long":
            source += b"\0"
        elif kind == "out":
            out_length = value
        elif kind == "work":
            work_length = value
        elif kind in ("word", "increment"):
            if kind == "increment":
                value = R.word(source, offset) + 1
            source = put_word(source, offset, value)
        else:
            raise ValueError("unknown frozen edit")
        cases.append({"name": name, "source": source, "out_length": out_length,
                      "work_length": work_length,
                      "core_expected": 11 if name == "nonnormalized_mass_sum" else 10,
                      "classification": "declared_rejection"})
    need(len(cases) == 40, "distinct case count")
    return cases


def materialize(inputs_root, output):
    inputs = pinned_inputs(inputs_root)
    need(not output.exists(), "create-only panel output")
    output.mkdir(parents=True)
    rows, originals = [], {}
    for case in distinct_cases(inputs):
        source = case["source"]
        name = case["name"]
        expected = None
        try:
            expected = R.forecast(source, case["out_length"], case["work_length"])
            need(case["core_expected"] == 0, "negative unexpectedly accepted: " + name)
        except R.Rejected as error:
            need(case["core_expected"] == error.code, "oracle rejection code differs: " + name)
            expected = {"core_rejection": error.code, "reason": str(error)}
        original = {key: value for key, value in case.items() if key != "source"}
        original.update(source_bytes=len(source), source_sha256=digest(source),
                        expected=expected, output_sentinel_hex="a5" * case["out_length"],
                        workspace_sentinel_hex="a5" * case["work_length"])
        repeats = 2 if case["core_expected"] == 0 else 1
        for repeat in range(repeats):
            row = dict(original, ordinal=len(rows), repeat=repeat,
                       input_file=f"{len(rows):02d}.input.bin")
            write_new(output / row["input_file"], source)
            rows.append(row)
        if case["core_expected"] == 0:
            originals[name] = expected["probability_bits"]
    need(len(rows) == 46, "native call schedule")
    need(originals["metadata_sequence_max"] == originals["original_t1"] and
         originals["changed_weight_same_tag"] == originals["original_t1"] and
         originals["t64_history_high_bit"] == originals["original_t64"], "read-only field independence")
    need(originals["original_seed"] == R.word(inputs["native_t1.bin"], 136),
         "actual retained first-step forecast equality")
    need(pinned_inputs(inputs_root) == inputs, "original input bytes changed during preparation")
    result = {"schema": "gaussian-causal-forecast.predeclared-panel.r0", "cases": rows,
              "distinct_positive_cases": 6, "positive_native_calls": 12,
              "negative_native_calls": 34, "total_native_calls": 46,
              "reference_arithmetic_actual": dict(R.TOTAL_ARITHMETIC),
              "native_execution_by_materializer": 0, "new_state_generation": 0,
              "new_observations": 0, "old_transition_execution": 0,
              "unsafe_alias_call": 0, "original_owner_or_adoption": 0}
    write_new(output / "PANEL.json", canonical(result))
    descriptor = os.open(output, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return {"cases": len(rows), "panel_sha256": digest(canonical(result)),
            "reference_arithmetic_actual": dict(R.TOTAL_ARITHMETIC), "native": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(materialize(args.inputs, args.output), sort_keys=True))
