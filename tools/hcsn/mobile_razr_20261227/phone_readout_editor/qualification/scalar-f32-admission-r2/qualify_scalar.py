#!/usr/bin/env python3
"""Directed arithmetic qualification; synthetic cases never count as episodes."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "source"))
import checked_edit as old
import checked_scalar_edit as new
import masked_readout as m

ORIGINAL_SHA = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ref(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(raw), "sha256": sha(raw)}


def write(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))


def invoke(case, proposer):
    return proposer(case["original"], case["features"], case["targets"], case["mask"],
                    case["protection"], training_episode_ids=case["training_episode_ids"],
                    validation=case["validation"], max_stored_update_norm=case["max_stored_update_norm"])


def synthetic_case():
    x = [0.0] * 70 + [1.0]
    target = [None] * 28
    target[22] = 1.0
    mask = [False] * 28
    mask[22] = True
    return {
        "original": struct.pack("<1988f", *([0.0] * 1988)),
        "features": [x], "targets": [target], "mask": [mask],
        "protection": [[False] * 28],
        "training_episode_ids": ["SYNTHETIC_numeric_train"],
        "validation": [{
            "episode_id": "SYNTHETIC_numeric_validation", "features": x.copy(),
            "expected_head": 22, "candidate_heads": [20, 22],
            "minimum_score": 0.5, "minimum_margin": 0.1, "protected_heads": [0, 20]}],
        "max_stored_update_norm": 2.0,
    }


def counterexample(kind):
    case = synthetic_case()
    flat = [0.0] * 1988
    if kind == "ordered_addition":
        flat[21 * 71:21 * 71 + 3] = [1.0, 1.0, -1.0]
        flat[21 * 71 + 70] = struct.unpack("<f", struct.pack("<I", 0x3effffff))[0]
        x = [1.0, 2.0 ** -24, 1.0] + [0.0] * 67 + [1.0]
    else:
        flat[21 * 71:21 * 71 + 2] = [1.0, -1.0]
        x = [16777217.0, 16777216.0] + [0.0] * 68 + [1.0]
    case["original"] = struct.pack("<1988f", *flat)
    case["validation"][0].update(features=x, expected_head=21, candidate_heads=[20, 21])
    return case


def serialized_case(case):
    result = copy.deepcopy(case)
    result["original_hex"] = result.pop("original").hex()
    result["synthetic"] = True
    result["independent_real_episode_count"] = 0
    return result


def cli_case(out, name, case, scalar=True, bad_profile=False):
    directory = out / name
    directory.mkdir()
    original = directory / "original.bin"
    original.write_bytes(case["original"])
    request = {key: copy.deepcopy(value) for key, value in case.items() if key != "original"}
    request.update(schema=new.REQUEST_SCHEMA if scalar else "hepta.phone-stem.frozen-edit-request.v2",
                   original_sha256=sha(case["original"]))
    if scalar:
        request["arithmetic_profile"] = "different-profile" if bad_profile else new.PROFILE
    request_path = directory / "request.json"
    write(request_path, request)
    candidate = directory / "candidate.bin"
    report_path = directory / "report.json"
    command = [sys.executable, "-B", str(ROOT / "tools/propose_edit.py"),
               "--request", str(request_path), "--request-sha256", sha(request_path.read_bytes()),
               "--original", str(original), "--candidate", str(candidate), "--report", str(report_path)]
    process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    (directory / "stdout").write_bytes(process.stdout)
    (directory / "stderr").write_bytes(process.stderr)
    write(directory / "COMMAND.json", {"argv": command, "returncode": process.returncode,
                                      "phone_calls": 0, "synthetic_input": True})
    report = json.loads(report_path.read_text())
    assert original.read_bytes() == case["original"]
    return {"request": ref(request_path), "original": ref(original), "command": ref(directory / "COMMAND.json"),
            "stdout": ref(directory / "stdout"), "stderr": ref(directory / "stderr"),
            "candidate": ref(candidate) if candidate.exists() else None,
            "returncode": process.returncode, "report": report, "original_unchanged": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    out.relative_to(ROOT)
    out.mkdir(parents=True, exist_ok=False)
    inputs = [ROOT / "inputs" / name for name in
              ("lsq_parameters.c", "EPISODE.json", "EDITOR-INPUTS.partial.json", "phone_head.original.bin")]
    sources = [ROOT / name for name in
               ("source/checked_edit.py", "source/masked_readout.py", "source/checked_scalar_edit.py",
                "tools/propose_edit.py", "qualify_scalar.py")]
    before = [ref(path) for path in inputs + sources]
    result = {
        "schema": "hepta.phone-readout.scalar-f32-admission-qualification.v1",
        "run_id": out.name, "qualifier_restored_after_executor_reset": True,
        "original_run_r1_raw_files_recovered": False, "arithmetic_profile": new.PROFILE,
        "passed": False, "checks": [], "inputs": before[:len(inputs)], "sources": before[len(inputs):],
        "phone_calls": 0, "actual_training_episode_count": 0, "real_b1_fitting_calls": 0,
        "synthetic_tests_are_independent_real_episodes": False, "model_adopted": False,
        "edited_device_differential_qualified": False, "hardware_precision_observed": False,
        "hexagon_compiler_arithmetic_contract_verified": False,
    }

    def record(name, payload):
        path = out / (name + ".json")
        write(path, payload)
        result["checks"].append({"name": name, "passed": True, "result": ref(path)})

    try:
        c_source = inputs[0].read_bytes()
        assert sha(c_source) == "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"
        match = re.search(r"const float lsq_w10\[1988\]\s*=\s*\{(.*?)\};", c_source.decode(), re.S)
        values = [float.fromhex(token.strip()[:-1]) for token in match[1].split(",") if token.strip()]
        original = struct.pack("<1988f", *values)
        assert sha(original) == ORIGINAL_SHA and original == inputs[3].read_bytes()
        episode = json.loads(inputs[1].read_text())
        partial = json.loads(inputs[2].read_text())
        candidates = episode["candidates"]
        features = [row["original_candidate"]["features71"] for row in candidates]
        assert features == partial["features"] and len(candidates) == 12
        observed = [row["original_candidate"]["phone_heads28"] for row in candidates]
        actual = new.scalar_scores(original, features)
        words = sum(struct.pack("<f", a) == struct.pack("<f", b)
                    for row_a, row_b in zip(actual, observed) for a, b in zip(row_a, row_b))
        assert words == 336
        matrix = [values[h * 71:(h + 1) * 71] for h in range(28)]
        f64 = m.outputs(matrix, features)
        diffs = [abs(a-b) for ra, rb in zip(f64, actual) for a, b in zip(ra, rb)]
        record("original_B1_readout", {
            "original_head_sha256": ORIGINAL_SHA, "independent_original_episodes": 1, "new_episodes": 0,
            "matching_f32_words": words, "f64_accumulation_difference_count": sum(x != 0 for x in diffs),
            "max_f64_accumulation_difference": max(diffs), "candidate_keys": [r["candidate_key"] for r in candidates],
            "observed_scores": observed, "scalar_reference_scores": actual, "f64_scores": f64})

        known = sum(sum(row) for row in partial["mask"])
        unknown = sum(value is None for row in partial["targets"] for value in row)
        assert (known, unknown) == (4, 332)
        assert partial["protection"] is None and partial["validation"] is None and partial["max_stored_update_norm"] is None
        real = {key: partial[key] for key in ("features", "targets", "mask", "protection",
                                              "training_episode_ids", "validation", "max_stored_update_norm")}
        real["original"] = original
        old_fit = m.masked_edit
        calls = []
        def forbidden_fit(*args, **kwargs):
            calls.append(True)
            raise AssertionError("Incomplete real B1 must never enter fitting")
        m.masked_edit = forbidden_fit
        try:
            selected, report = invoke(real, new.propose_edit)
        finally:
            m.masked_edit = old_fit
        assert selected == original and not report["accepted"] and not calls
        record("incomplete_real_B1_refused", {"proposal": report, "known_positive_coordinates": known,
                                           "unknown_coordinates": unknown, "fitting_calls": len(calls)})

        for kind in ("ordered_addition", "input_conversion"):
            case = counterexample(kind)
            old_selected, old_report = invoke(case, old.propose_edit)
            selected, report = invoke(case, new.propose_edit)
            assert old_report["accepted"] and old_selected != case["original"]
            assert not report["accepted"] and selected == case["original"]
            assert report["rejection_code"] == "SCALAR_F32_HELDOUT_ACTION_FAILED"
            record(kind + "_counterexample", {"input": serialized_case(case),
                                               "original_proposal": old_report, "scalar_proposal": report})

        fit_case = counterexample("input_conversion")
        fit_case["validation"] = synthetic_case()["validation"]
        x = [16777217.0, 16777216.0] + [0.0] * 68 + [1.0]
        target = [None] * 28
        target[21] = 1.0
        mask = [False] * 28
        mask[21] = True
        fit_case["features"].append(x)
        fit_case["targets"].append(target)
        fit_case["mask"].append(mask)
        fit_case["protection"].append([False] * 28)
        fit_case["training_episode_ids"].append("SYNTHETIC_numeric_train")
        old_selected, old_report = invoke(fit_case, old.propose_edit)
        selected, report = invoke(fit_case, new.propose_edit)
        assert old_report["accepted"] and old_selected != fit_case["original"]
        assert selected == fit_case["original"] and report["rejection_code"] == "SCALAR_F32_FIT_FAILED"
        record("fit_rounding_counterexample", {"input": serialized_case(fit_case),
                                              "original_proposal": old_report, "scalar_proposal": report})

        good = synthetic_case()
        good["features"][0][0] = 1.0
        good["validation"][0]["features"] = good["features"][0].copy()
        good["features"].append([0.0] * 70 + [1.0])
        good["targets"].append([None] * 28)
        good["mask"].append([False] * 28)
        protect = [False] * 28
        protect[22] = True
        good["protection"].append(protect)
        good["training_episode_ids"].append("SYNTHETIC_numeric_train")
        selected, report = invoke(good, new.propose_edit)
        assert report["accepted"] and selected != good["original"]
        assert report["scalar_fit"]["protected_coordinates"] == 1
        assert report["scalar_fit"]["max_protected_output_delta"] == 0
        record("synthetic_protected_proposal", {"input": serialized_case(good), "scalar_proposal": report})

        overflow = synthetic_case()
        overflow["validation"][0]["features"][0] = 1e39
        _, old_report = invoke(overflow, old.propose_edit)
        selected, report = invoke(overflow, new.propose_edit)
        assert old_report["accepted"]
        assert selected == overflow["original"] and report["rejection_code"] == "SCALAR_F32_RANGE"
        record("finite_f64_outside_f32_range", {"input": serialized_case(overflow),
                                               "original_proposal": old_report, "scalar_proposal": report})

        for name, case, scalar, bad_profile, expected in (
            ("cli_scalar_accept", good, True, False, 0),
            ("cli_scalar_refuse", counterexample("ordered_addition"), True, False, 2),
            ("cli_legacy_preserved", counterexample("ordered_addition"), False, False, 0),
            ("cli_profile_mismatch", good, True, True, 2)):
            observed = cli_case(out, name, case, scalar, bad_profile)
            assert observed["returncode"] == expected
            assert observed["report"]["accepted"] == (expected == 0)
            assert observed["report"]["candidate_written"] == (expected == 0)
            assert (observed["candidate"] is not None) == (expected == 0)
            if bad_profile:
                assert observed["report"]["rejection_code"] == "FROZEN_ARITHMETIC_PROFILE"
            record(name + "_observed", observed)

        assert before == [ref(path) for path in inputs + sources]
        result.update(passed=True, original_input_and_source_bytes_unchanged=True)
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        result["check_count"] = len(result["checks"])
        write(out / "RESULT.json", result)
        print(json.dumps({"run_id": result["run_id"], "passed": result["passed"], "check_count": result["check_count"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
