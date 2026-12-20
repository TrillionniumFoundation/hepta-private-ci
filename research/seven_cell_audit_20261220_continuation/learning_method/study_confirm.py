"""One sealed confirmation pass after both external pins and all profile restores."""

from pathlib import Path

import numpy as np
from calibration_core import metrics
from study_calibrate import load_profiles
from study_data import make_panel, retain_panel
from study_fit import load_candidates
from study_io import (
    add,
    cases,
    cost_scope,
    finish,
    read,
    save_arrays,
    seal_directory,
    sha,
    write,
)
from study_models import ARMS, margin, panel_features
from study_report import LIMITS, aggregate, alpha_summary, comparisons, dense_mac


def confirm(root, p, source_pin, candidate_pin, calibration_pin, start, costs):
    root = Path(root)
    restored, candidate_seal = load_candidates(
        root, p, source_pin, candidate_pin, costs
    )
    profiles, calibration_seal = load_profiles(
        root, p, source_pin, candidate_pin, calibration_pin, restored, costs
    )
    # Every model, optimizer and scalar profile is restored before generating a label.
    output = root / "confirmation"
    output.mkdir(exist_ok=False)
    retained, observations = [], []
    for case in cases(p):
        directory = output / case["name"]
        directory.mkdir()
        with cost_scope(costs, "casework") as local:
            panels = []
            for task in (0, 1):
                for family in (0, 1):
                    name = f"task{task}-family{family}"
                    data = make_panel(
                        p,
                        case,
                        "confirmation",
                        task,
                        0,
                        64,
                        family=family,
                        clock=9,
                        sealed=True,
                    )
                    descriptor = retain_panel(directory / "panels", name, data)
                    add(
                        local,
                        "information",
                        {"confirmation_labels": 64, "panel_generation_calls": 1},
                    )
                    features = panel_features(data, local, "confirmation_features")
                    predictions = {}
                    for arm in ARMS:
                        raw = margin(
                            restored[case["name"]][arm],
                            data,
                            features,
                            local,
                            "prediction_" + arm,
                        )
                        predictions[arm + ":raw"] = raw
                        predictions[arm + ":calibrated"] = (
                            profiles[case["name"]][arm]["alpha"] * raw
                        )
                        add(local, "calibrated_margin", {"scalar_multiplications": 64})
                    predictions["uniform:uniform"] = np.zeros(64)
                    if task == 0:
                        predictions["ordinary_source:raw"] = margin(
                            restored[case["name"]]["ordinary_source"],
                            data,
                            features,
                            local,
                            "ordinary_source_diagnostic",
                        )
                    scores = {}
                    for key, value in predictions.items():
                        score = metrics(value, data["labels"], local, "panel_scoring")
                        score["accuracy"] = 1.0 - score["error"]
                        scores[key] = score
                    arrays = {
                        key.replace(":", "__"): value
                        for key, value in predictions.items()
                    }
                    predictions_pin = save_arrays(
                        directory / "predictions" / (name + ".npz"),
                        labels=data["labels"],
                        **arrays,
                    )
                    panels.append(
                        {
                            "task": task,
                            "family": family,
                            "input": descriptor,
                            "predictions_sha256": predictions_pin,
                            "scores": scores,
                        }
                    )
                    observations.append(
                        {
                            "case_index": case["index"],
                            "seed": case["seed"],
                            "rho": case["rho"],
                            "task": task,
                            "family": family,
                            "labels": data["labels"],
                            "predictions": predictions,
                        }
                    )
            record = {
                "case": case,
                "source_pin": source_pin,
                "candidate_pin": candidate_pin,
                "calibration_pin": calibration_pin,
                "panels": panels,
                "costs": local,
                "status": "completed",
            }
            write(directory / "RECORD.json", record)
            index_pin = seal_directory(directory)
            retained.append(
                {
                    "case": case,
                    "index_sha256": index_pin,
                    "record_sha256": sha(directory / "RECORD.json"),
                }
            )
    groups = aggregate(p, observations, costs)
    report = {
        "groups": groups,
        "comparisons": comparisons(p, groups),
        "alphas": alpha_summary(profiles),
        "interpretation_limits": LIMITS,
        "fixture": bool(p.get("fixture_mode")),
    }
    report_pin = write(root / "REPORT.json", report)
    fit = candidate_seal["executed_training_dense_mac"]
    calibration = dense_mac(calibration_seal["costs"])
    confirmation = dense_mac(costs)
    failed = []
    for path in sorted((root / "FAILURES").glob("*.json")):
        value = read(path)
        partial = value.get("partial_operator_receipt") or {}
        known = dense_mac(value["costs"]) + partial.get("costs", {}).get("dense_mac", 0)
        incomplete = sum(
            v
            for key, v in value["costs"].items()
            if key.endswith("_incomplete_dense_mac_upper_bound")
        )
        incomplete += partial.get("costs", {}).get(
            "incomplete_dense_mac_upper_bound", 0
        )
        failed.append(
            {
                "path": str(path.relative_to(root)),
                "sha256": sha(path),
                "stage": value["stage"],
                "known_completed_dense_mac": known,
                "incomplete_dense_mac_upper_bound": incomplete,
                "timing": value["timing"],
            }
        )
    body = {
        "schema": "hepta.macro-replay-result.v1",
        "status": "completed",
        "cases": retained,
        "candidate_pin": candidate_pin,
        "calibration_pin": calibration_pin,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "report_sha256": report_pin,
        "fixture": bool(p.get("fixture_mode")),
        "primary": report["comparisons"]["primary"],
        "sampling_unit": "seed",
        "executed_dense_mac": {
            "training": fit,
            "calibration": calibration,
            "confirmation": confirmation,
            "successful_stages_total": fit + calibration + confirmation,
            "failed_invocations_known": sum(
                v["known_completed_dense_mac"] for v in failed
            ),
        },
        "retained_failures": failed,
        "interpretation_limits": LIMITS,
    }
    result_pin = finish(root, source_pin, "RESULT.json", body, start, costs)
    files = {
        str(path.relative_to(root)): {"sha256": sha(path), "bytes": path.stat().st_size}
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    artifact_pin = write(
        root / "ARTIFACT_MANIFEST.json",
        {
            "files": files,
            "bytes_excluding_this_manifest": sum(v["bytes"] for v in files.values()),
            "result_sha256": result_pin,
            "source_pin": source_pin,
        },
    )
    return {"result_sha256": result_pin, "artifact_manifest_sha256": artifact_pin}
