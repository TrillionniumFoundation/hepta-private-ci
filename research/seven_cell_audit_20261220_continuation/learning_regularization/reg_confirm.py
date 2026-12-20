"""One confirmation release after complete candidate and scalar-profile seals."""

from pathlib import Path

import numpy as np
from calibration_core import metrics
from reg_calibrate import load_profiles
from reg_io import add, arrays, cases, clock, seal, timing, write
from reg_report import comparison_rows
from reg_study import load_fits, margin, retain_panel
from study_data import make_panel


def confirm(root, p, source_pin, fit_pin, cal_pin):
    root = Path(root)
    start, costs = clock(), {}
    models, fits = load_fits(root, p, source_pin, fit_pin)
    profiles, calibration = load_profiles(root, p, source_pin, fit_pin, cal_pin, models)
    output = root / "confirmation"
    output.mkdir(exist_ok=False)
    observations, entries = [], []
    try:
        for case in cases(p):
            directory = output / case["name"]
            directory.mkdir()
            panel_rows = []
            for task in (0, 1):
                for family in (0, 1):
                    name = f"task{task}-family{family}"
                    panel = make_panel(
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
                    add(
                        costs,
                        "information",
                        {"confirmation_labels": 64, "panel_calls": 1},
                    )
                    descriptor = retain_panel(directory / "panels", name, panel)
                    predictions = {}
                    for arm in p["arms"]:
                        raw = margin(
                            models[case["name"]][arm],
                            panel,
                            costs,
                            "confirmation_prediction_" + arm,
                        )
                        predictions[arm + "__raw"] = raw
                        predictions[arm + "__calibrated"] = (
                            profiles[case["name"]][arm]["alpha"] * raw
                        )
                        add(costs, "calibrated_margin", {"scalar_multiplications": 64})
                    predictions["uniform__raw"] = np.zeros(64)
                    predictions["uniform__calibrated"] = predictions["uniform__raw"]
                    scores = {}
                    for key, value in predictions.items():
                        arm, profile = key.split("__")
                        score = metrics(value, panel["labels"], costs, "scoring")
                        score["accuracy"] = 1 - score["error"]
                        scores[key] = score
                        observations.append(
                            {
                                "seed": case["seed"],
                                "rho": case["rho"],
                                "task": task,
                                "family": family,
                                "arm": arm,
                                "profile": profile,
                                **score,
                            }
                        )
                    if task == 0:
                        predictions["ordinary_source__raw"] = margin(
                            models[case["name"]]["ordinary_source"],
                            panel,
                            costs,
                            "ordinary_source_diagnostic",
                        )
                        scores["ordinary_source__raw"] = metrics(
                            predictions["ordinary_source__raw"],
                            panel["labels"],
                            costs,
                            "scoring",
                        )
                    pred_pin = arrays(
                        directory / "predictions" / (name + ".npz"),
                        labels=panel["labels"],
                        **predictions,
                    )
                    panel_rows.append(
                        {
                            "input": descriptor,
                            "predictions_sha256": pred_pin,
                            "scores": scores,
                        }
                    )
            write(
                directory / "RECORD.json",
                {
                    "case": case,
                    "source_pin": source_pin,
                    "fit_pin": fit_pin,
                    "calibration_pin": cal_pin,
                    "panels": panel_rows,
                },
            )
            entries.append({"case": case, "index_pin": seal(directory)})
        report = comparison_rows(p, observations)
        report["all_panel_scores"] = observations
        report["limits"] = [
            "Same model family; same input and gradient-row budgets, not same MAC.",
            "Fixed 0.1 factor, not optimized regularization; only synthetic linear teacher.",
            "NumPy study, zero HIA native calls/adoptions/RSI qualifications.",
        ]
        report_pin = write(root / "REPORT.json.gz", report)
        body = {
            "status": "completed",
            "source_pin": source_pin,
            "fit_pin": fit_pin,
            "calibration_pin": cal_pin,
            "cases": entries,
            "report_pin": report_pin,
            "costs": costs,
            "fit_costs": fits["costs"],
            "calibration_costs": calibration["costs"],
            "timing": timing(start),
            "primary": report["primary"],
            "native_calls": 0,
        }
        return write(root / "RESULT.json", body)
    except Exception as error:
        write(
            root / "CONFIRMATION_FAILURE.json",
            {
                "error": repr(error),
                "costs": costs,
                "timing": timing(start),
                "automatic_retry": False,
            },
        )
        raise
