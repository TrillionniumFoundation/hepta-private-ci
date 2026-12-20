"""Targeted failure-accounting and receipt fixtures; no formal samples."""

import argparse
import hashlib
import json
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [
    str(HERE),
    str(REPO / "scripts"),
    str(REPO / "research/seven_cell_audit_20261219/calibrated_fresh"),
]
import numpy as np
import run as cli
import study_calibrate
import study_confirm
import study_fit
from neural_fit import CandidateFailure, initial_pair
from study_io import cases, clock, fixture_protocol, read, sha, write


def broken_forward(*args, **kwargs):
    raise RuntimeError("deliberate deterministic prediction failure")


def failure_accounting(output, p):
    root = output / "fit_failure"
    root.mkdir()

    def fail_case(*args):
        args[-1]["training_dense_mac"] = 7
        raise CandidateFailure(
            "deliberate partial operator",
            {
                "status": "failed",
                "costs": {"dense_mac": 11, "incomplete_dense_mac_upper_bound": 13},
            },
        )

    argv = [
        "run.py",
        "fit",
        "--root",
        str(root),
        "--source-pin",
        "a" * 64,
        "--case-index",
        "0",
    ]
    with ExitStack() as stack:
        stack.enter_context(patch.object(sys, "argv", argv))
        stack.enter_context(
            patch.object(cli, "bootstrap", return_value=({}, set(), {}))
        )
        stack.enter_context(patch.object(cli, "origins", return_value={}))
        stack.enter_context(patch("study_io.load", return_value=(p, {})))
        stack.enter_context(patch.object(study_fit, "fit_case", side_effect=fail_case))
        try:
            cli.main()
        except CandidateFailure:
            pass
        else:
            raise AssertionError("fit failure disappeared")
    records = list((root / "FAILURES").glob("*.json"))
    assert len(records) == 1
    value = read(records[0])
    assert value["costs"] == {"casework_training_dense_mac": 7}
    assert value["partial_operator_receipt"]["costs"] == {
        "dense_mac": 11,
        "incomplete_dense_mac_upper_bound": 13,
    }
    outcomes = {"fit_completed_dense_mac": 18, "fit_incomplete_upper_bound": 13}
    for stage in ("calibration", "confirmation"):
        root = output / (stage + "_failure")
        root.mkdir()
        write(root / "PROTOCOL.json", p)
        costs = {}
        values = {
            name: initial_pair(82593)
            for name in ("frozen_joint", "parallel_joint", "coupled_joint")
        }
        values.update(ordinary26=np.zeros(26), ordinary_source=np.zeros(26))
        values["parallel_joint"].pred.forward = broken_forward
        restored = {"82593-0": values}
        module = study_calibrate if stage == "calibration" else study_confirm
        with ExitStack() as stack:
            stack.enter_context(
                patch.object(module, "load_candidates", return_value=(restored, {}))
            )
            if stage == "confirmation":
                profiles = {
                    "82593-0": {
                        arm: {"alpha": 0.5}
                        for arm in (
                            "frozen_joint",
                            "ordinary26",
                            "parallel_joint",
                            "coupled_joint",
                        )
                    }
                }
                stack.enter_context(
                    patch.object(module, "load_profiles", return_value=(profiles, {}))
                )
            try:
                if stage == "calibration":
                    module.calibrate(root, p, "a" * 64, "b" * 64, clock(), costs)
                else:
                    module.confirm(
                        root, p, "a" * 64, "b" * 64, "c" * 64, clock(), costs
                    )
            except RuntimeError as error:
                assert "deterministic prediction failure" in str(error)
            else:
                raise AssertionError("prediction failure disappeared")
        n = 128 if stage == "calibration" else 64
        assert costs["casework_prediction_frozen_joint_dense_mac"] == 1264 * n
        assert costs["casework_prediction_ordinary26_dense_mac"] == 26 * n
        assert costs["casework_prediction_parallel_joint_dense_mac"] == 22 * n
        assert (
            costs["casework_prediction_parallel_joint_incomplete_dense_mac_upper_bound"]
            == 1242 * n
        )
        assert not (root / "CALIBRATION_SEAL.json").exists()
        assert not (root / "RESULT.json").exists()
        write(root / "OBSERVED_FAILURE_COSTS.json", costs)
        outcomes[stage] = {
            "completed_prediction_dense_mac": 1312 * n,
            "incomplete_prediction_upper_bound": 1242 * n,
        }
    return outcomes


def receipt_binding(output, p):
    case = cases(p)[0]
    outcomes = []
    for mutation in (
        None,
        "index_sha256",
        "record_sha256",
        "source_pin",
        "status",
        "case",
    ):
        root = output / ("receipt_" + (mutation or "valid"))
        directory = root / "cases" / case["name"]
        directory.mkdir(parents=True)
        write(directory / "INDEX.json", {"fixture": True})
        write(directory / "RECORD.json", {"fixture": True})
        write(root / "PROTOCOL.json", p)
        receipt = {
            "case": case,
            "index_sha256": sha(directory / "INDEX.json"),
            "record_sha256": sha(directory / "RECORD.json"),
            "source_pin": "a" * 64,
            "status": "completed",
        }
        if mutation == "case":
            receipt[mutation] = dict(case, seed=82594)
        elif mutation:
            receipt[mutation] = "deliberate-mismatch"
        cost = p["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
        write(
            root / "FIT_RUNS/cases-0.json",
            {
                "status": "completed",
                "source_pin": "a" * 64,
                "case_indices": [0],
                "cases": [receipt],
                "timing": {},
                "costs": {"casework_training_dense_mac": cost},
            },
        )
        record = {"models": {}, "costs": {"training_dense_mac": cost}, "timing": {}}
        with (
            patch.object(
                study_fit, "checked_case", return_value=({}, record)
            ) as checked,
            patch.object(study_fit, "finish", return_value="sealed"),
        ):
            if mutation:
                try:
                    study_fit.seal_candidates(root, p, "a" * 64, clock(), {})
                except ValueError as error:
                    assert "case receipt differs" in str(error)
                else:
                    raise AssertionError("mismatched original receipt was accepted")
                checked.assert_not_called()
            else:
                assert (
                    study_fit.seal_candidates(root, p, "a" * 64, clock(), {})
                    == "sealed"
                )
                checked.assert_called_once()
        outcomes.append(
            {"mutation": mutation, "status": "rejected" if mutation else "accepted"}
        )
    return outcomes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    p = fixture_protocol(read(HERE / "protocol.json"))
    source = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in HERE.glob("*.py")
    }
    write(output / "SOURCE_PINS.json", source)
    try:
        result = {
            "status": "PASS",
            "formal_data_generated": False,
            "generator": "deterministic_sinusoidal_smoke_v1 only",
            "scope": "targeted paths with controlled mocks; full cold path is tested by smoke.py",
            "failure_accounting": failure_accounting(output, p),
            "original_receipt_binding": receipt_binding(output, p),
        }
        write(output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        write(
            output / "FAILURE.json",
            {"error": repr(error), "formal_data_generated": False},
        )
        raise


if __name__ == "__main__":
    main()
