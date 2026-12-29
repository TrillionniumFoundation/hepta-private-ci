"""Readout-only HIA qualification of the actual 27/28-column saved weights."""

import sys
sys.dont_write_bytecode = True

import argparse
import ctypes
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path("/tmp/hcsn_85cbbb4d4f72")
PROBE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "hepta-current"))
from tools.hcsn.stem_cell_20261229.native import NativeHCSN, Q24
from tools.hcsn.stem_cell_20261229.model import ACTIONS, ROLES


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def signed_truncate(value, divisor):
    return value // divisor if value >= 0 else -((-value) // divisor)


def independent_integer_oracle(features, weights):
    # All actual parameters/features are inside [-8, 8], so Python's
    # nearest-even round(value * 2**24) is exact for the scaled binary64 input.
    x = [int(round(float(value) * Q24)) for value in features]
    result = []
    for row in weights:
        w = [int(round(float(value) * Q24)) for value in row]
        total = sum(a * b for a, b in zip(w, x, strict=True))
        if abs(total) >= 1 << 63:
            raise ValueError("independent integer bound failed")
        result.append(signed_truncate(total, Q24))
    return np.array(result, dtype=np.int64)


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    frozen = json.loads((ROOT / "qualification_v3/result.json").read_text())
    parent_identity = frozen["hia"]["identity"]
    elf = ROOT / "qualification_v3/native/hcsn_state_readout.so"
    source = ROOT / "hepta-current/tools/hcsn/stem_cell_20261229"
    if sha(elf) != parent_identity["elf_sha256"]:
        raise ValueError("frozen HIA ELF identity mismatch")
    for name, expected in frozen["source_sha256"].items():
        if sha(source / name) != expected:
            raise ValueError("frozen v3 source changed: " + name)
    cases = json.loads((PROBE / "run_v1/evaluation-traces.json").read_text())
    paths = {
        "base": PROBE / "run_v1/parent-weights.npy",
        "first": PROBE / "run_v1/freshness-model/weights.npy",
        "second": PROBE / "run_v1/timing-model/weights.npy",
    }
    weights_hashes = {name:sha(path) for name, path in paths.items()}
    protocol = dict(
        schema="hepta.hcsn.feature-growth-hia-readout.protocol.v1",
        elf_sha256=sha(elf), core_sha256=parent_identity["core_sha256"],
        frozen_native_wrapper_sha256=frozen["source_sha256"]["native.py"],
        probe_sha256=sha(Path(__file__)), actual_weights_file_sha256=weights_hashes,
        feature_trace_sha256=sha(PROBE / "run_v1/evaluation-traces.json"),
        expected_dense_calls=330, output_rows_per_call=44,
        tested_widths=[26, 27, 28], maximum_absolute_f64_error=4e-5,
        require_exact_independent_integer_oracle=True,
        scope="HIA dense_readout only; feature/state construction remains on CPU",
        no_new_gpu_qualification=True, no_production_owner_adoption=True,
    )
    write_json(output / "protocol.json", protocol)

    # Reuse the already frozen ELF without invoking the building constructor.
    # The unmodified NativeHCSN.readout wrapper still performs all original
    # dimension, Q24, and signed-i64 accumulation validation.
    native = NativeHCSN.__new__(NativeHCSN)
    native.directory = output
    native.identity = dict(parent_identity)
    native.library = ctypes.CDLL(str(elf))
    native.library.dense_readout.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
    native.library.dense_readout.restype = ctypes.c_uint64
    native.native_calls = {"renewal_step": 0, "dense_readout": 0, "lowpass_q24": 0}
    native.observations = []
    weights = {name:np.load(path, allow_pickle=False).reshape(44, -1) for name, path in paths.items()}
    calls = []
    maximum_error = 0.
    scalar_count = 0
    action_count = 0

    def evaluate(name, trace, label):
        nonlocal maximum_error, scalar_count, action_count
        x = np.array(trace["features"], dtype=np.float64)
        original_x, original_w = x.tobytes(), weights[name].tobytes()
        actual = native.readout(x, weights[name], np.zeros(44))
        actual_integer = np.rint(actual * Q24).astype(np.int64)
        expected_integer = independent_integer_oracle(x, weights[name])
        np.testing.assert_array_equal(actual_integer, expected_integer)
        error = float(np.max(np.abs(actual - weights[name] @ x)))
        assert error <= protocol["maximum_absolute_f64_error"]
        maximum_error = max(maximum_error, error)
        decision = actual.reshape(len(ROLES), 4)[ROLES.index("Decision")]
        action = "WAIT" if x[5] == 0 else ACTIONS[int(np.argmax(decision))]
        assert action == trace["action"]
        assert original_x == x.tobytes() and original_w == weights[name].tobytes()
        scalar_count += 44
        action_count += 1
        calls.append(dict(label=label, model=name, columns=len(x), action=action,
                          expected_action=trace["action"], maximum_f64_error=error,
                          integer_readouts=actual_integer.tolist()))
        return actual_integer

    legacy_preserved = 0
    for case in cases["old_domain"]:
        for index, (base, first, second) in enumerate(zip(
                case["base"], case["stage1"], case["stage2"], strict=True)):
            old_value = evaluate("base", base, case["name"] + "/" + str(index))
            new_value1 = evaluate("first", first, case["name"] + "/" + str(index))
            new_value2 = evaluate("second", second, case["name"] + "/" + str(index))
            np.testing.assert_array_equal(old_value, new_value1)
            np.testing.assert_array_equal(old_value, new_value2)
            legacy_preserved += 88
    retained_first_rule = 0
    for index, case in enumerate(cases["freshness"]):
        value1 = evaluate("first", case["first"], "freshness/" + str(index))
        value2 = evaluate("second", case["retained"], "freshness-retained/" + str(index))
        np.testing.assert_array_equal(value1, value2)
        retained_first_rule += 44
    for index, case in enumerate(cases["timing"]):
        evaluate("second", case["current"], "timing/" + str(index))
    assert native.native_calls == {"renewal_step": 0, "dense_readout": 330, "lowpass_q24": 0}
    assert scalar_count == 14520 and action_count == 330
    assert legacy_preserved == 4752 and retained_first_rule == 2112
    assert all(sha(path) == weights_hashes[name] for name, path in paths.items())
    assert sha(elf) == protocol["elf_sha256"] and sha(Path(__file__)) == protocol["probe_sha256"]
    assert all(sha(source / name) == expected for name, expected in frozen["source_sha256"].items())
    native.write_observations()
    write_json(output / "readouts.json", calls)
    result = dict(
        schema="hepta.hcsn.feature-growth-hia-readout.result.v1", passed=True,
        actual_dense_readout_calls=330, other_native_kernel_calls=0,
        actual_output_scalars=scalar_count, independent_integer_oracle_exact=True,
        old26_to27_and28_preserved_integer_scalars=legacy_preserved,
        first_rule_preserved_after_second_growth_integer_scalars=retained_first_rule,
        native_cpu_actions_agree=[action_count, 330],
        new_rule_tasks=dict(freshness_stage1=[48, 48], freshness_retained_stage2=[48, 48], timing=[72, 72]),
        maximum_absolute_f64_readout_error=maximum_error,
        predeclared_absolute_error_budget=protocol["maximum_absolute_f64_error"],
        tested_widths=[26, 27, 28], elf_sha256=protocol["elf_sha256"],
        weights_unchanged=True, frozen_v3_sources_and_elf_unchanged=True,
        gradients=False, optimizer_steps=0, gpu_used=False, production_owner_adopted=False,
        scope=protocol["scope"], limitations=[
            "Metadata predicates and HCSN state advancement were not executed by this new native probe",
            "This is not a new full GPU, end-to-end HIA, or production-model qualification",
            "No machine-code refinement theorem or semantic-generalization claim",
        ])
    write_json(output / "result.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)

