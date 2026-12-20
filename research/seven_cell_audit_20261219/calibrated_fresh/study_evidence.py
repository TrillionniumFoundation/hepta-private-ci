"""External pins, source closure, immutable artifacts and stage clocks."""

import hashlib
import json
import os
from pathlib import Path

import numpy as np
from calibration_core import charge
from hepta_cells.coupled_study import source_manifest as base_sources
from hepta_cells.joint_continual_evidence_v2 import clock, elapsed, seal_fit, verify_fit
from hepta_cells.population_closure import write_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    root = Path(__file__).resolve().parent
    result = {"scripts/" + name: value for name, value in base_sources().items()}
    result.update(
        {
            "calibrated_fresh/" + path.name: sha(path)
            for path in sorted(root.glob("*.py"))
        }
    )
    result["coupled_fresh_protocol.json"] = sha(
        root.parent / "coupled_fresh_protocol.json"
    )
    return result


def protocol(path):
    value = json.loads(Path(path).read_text())
    base = json.loads(
        (
            Path(__file__).resolve().parent.parent / "coupled_fresh_protocol.json"
        ).read_text()
    )
    base["seeds"] = list(range(2026122081, 2026122089))
    if (
        value["schema"] != "hepta.calibrated-fresh-study.v1"
        or value["base_fit_protocol"] != base
    ):
        raise ValueError("the frozen original fit with eight new seeds is required")
    spec, cal, confirm = (
        value["linear_baseline"],
        value["calibration"],
        value["confirmation"],
    )
    checks = [
        spec["dimensions"] == 26,
        spec["l2_lambda"] == 0.1,
        spec["full_batch_updates"] == 256,
        spec["regularize_context_biases"] is True,
        spec["normalization"] == "none",
        spec["initial_weights"] == "zero",
        spec["training_rows"] == {"warmup_replay": 64, "new_train": 24},
        value["prediction_arms"]
        == ["frozen", "independent8", "independent36", "coupled8", "replay_logistic"],
        cal["semantic_role"] == "calibration",
        cal["generator_role"] == "old",
        cal["batch"] == 7,
        cal["logical_release_clock"] == 9,
        cal["task_indices"] == [0, 1],
        cal["family_indices"] == [0],
        cal["rows_per_task"] == 64,
        cal["interval"] == [0.0, 1.0],
        cal["interior_bisection_maximum"] == 64,
        confirm["generator_role"] == "confirmation",
        confirm["tasks"] == [0, 1],
        confirm["families"] == [0, 1],
        confirm["rows_per_panel"] == 64,
        confirm["batch"] == 0,
        confirm["metrics"] == ["nll", "error", "brier", "ece_10bin"],
        confirm["logical_release_clock"] == 9,
        confirm["no_confirmation_fallback_or_retuning"] is True,
    ]
    if not all(checks):
        raise ValueError("calibration or replay presets differ from the frozen study")
    return value


def keys(p):
    base = p["base_fit_protocol"]
    return [
        (seed, rho)
        for seed in base["seeds"]
        for rho in range(len(base["correlations"]))
    ]


def case_name(seed, rho):
    return f"{seed}-{rho}"


def pinned(path, expected):
    if not expected or sha(path) != expected:
        raise ValueError("artifact differs from the external caller's pin")
    return json.loads(Path(path).read_text())


def complete_cases(rows, p):
    if len(rows) != len(keys(p)) or {(r["seed"], r["rho"]) for r in rows} != set(
        keys(p)
    ):
        raise ValueError("the complete distinct case set is required")


def verify_directory(root, expected, meter):
    verify_fit({"root": root, "fit_evidence_sha256": expected})
    rows = json.loads((root / "FIT_EVIDENCE.json").read_text())["files"]
    charge(
        meter,
        "artifact_validation",
        files_verified=len(rows) + 1,
        sealed_file_bytes=sum(row["bytes"] for row in rows),
    )


def save_arrays(path, **arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())


def failure(root, stage, start, error, meter):
    write_json(
        root / ("FAILED_" + stage + ".json"),
        {
            "stage": stage,
            "error": f"{type(error).__name__}: {error}",
            "timing": elapsed(start),
            "costs": dict(meter),
            "receipt": getattr(error, "receipt", None),
            "automatic_restart": False,
        },
    )


def finish_seal(root, name, body, start, original_sources):
    if sources() != original_sources:
        raise ValueError("source changed during the stage")
    body.update(
        timing=elapsed(start),
        source=original_sources,
        timing_scope="stage entry before source/protocol/restore through completion; final seal persistence excluded",
    )
    write_json(root / name, body)
    print(
        json.dumps(
            {
                "status": body["status"],
                "seal_sha256": sha(root / name),
                "wall_seconds": body["timing"]["wall_seconds"],
            }
        ),
        flush=True,
    )


__all__ = ["clock", "elapsed", "seal_fit", "write_json"]
