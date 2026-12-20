"""Fresh calibration only after the full externally pinned fit set restores."""

from pathlib import Path

import numpy as np
from calibration_core import fit_alpha
from reg_barriers import require_final
from reg_cost import generate_panel
from reg_io import arrays, cases, clock, pinned, seal, sha, timing, verify, write
from reg_study import identity, load_fits, margin, retain_panel


def calibrate(root, p, source_pin, fit_pin):
    root = Path(root)
    start, costs = clock(), {}
    models, _ = load_fits(root, p, source_pin, fit_pin)
    output = root / "calibration"
    output.mkdir(exist_ok=False)
    entries = []
    try:
        for case in cases(p):
            directory = output / case["name"]
            directory.mkdir()
            panels, inputs = [], []
            for task in (0, 1):
                value = generate_panel(
                    p,
                    case,
                    "old",
                    task,
                    7,
                    64,
                    costs,
                    "calibration_information",
                    clock=9,
                )
                inputs.append(retain_panel(directory / "panels", f"task{task}", value))
                panels.append(value)
            combined = {
                key: np.concatenate([x[key] for x in panels])
                for key in ("features", "episodes", "labels")
            }
            profiles, predictions = {}, {}
            for arm in p["arms"]:
                model = models[case["name"]][arm]
                raw = margin(model, combined, costs, "calibration_prediction_" + arm)
                predictions[arm] = raw
                fitted = fit_alpha(raw, combined["labels"], 64, costs, "alpha_" + arm)
                profiles[arm] = {
                    "alpha": fitted["alpha"],
                    "model_identity": identity(model),
                    "fit_pin": fit_pin,
                    "source_pin": source_pin,
                    "calibration": fitted,
                }
            arrays(directory / "MARGINS.npz", labels=combined["labels"], **predictions)
            write(directory / "PROFILES.json", profiles)
            write(
                directory / "RECORD.json",
                {
                    "case": case,
                    "inputs": inputs,
                    "source_pin": source_pin,
                    "fit_pin": fit_pin,
                    "status": "completed",
                },
            )
            entries.append(
                {
                    "case": case,
                    "index_pin": seal(directory),
                    "profiles_pin": sha(directory / "PROFILES.json"),
                }
            )
        body = {
            "source_pin": source_pin,
            "fit_pin": fit_pin,
            "cases": entries,
            "status": "prepared",
            "costs": costs,
            "timing": timing(start),
            "confirmation_labels_generated": False,
        }
        name = "PROPOSED_CALIBRATION_SEAL.json"
        return {"prepared_path": name, "prepared_pin": write(root / name, body)}
    except Exception as error:
        write(
            root / "CALIBRATION_FAILURE.json",
            {
                "error": repr(error),
                "costs": costs,
                "timing": timing(start),
                "automatic_retry": False,
            },
        )
        raise


def load_profiles(root, p, source_pin, fit_pin, cal_pin, models):
    root = Path(root)
    sealed = require_final(
        root, "CALIBRATION_SEAL.json", cal_pin, "calibrate", source_pin
    )
    if sealed["source_pin"] != source_pin or sealed["fit_pin"] != fit_pin:
        raise ValueError("calibration source/candidate pin mismatch")
    if [row["case"] for row in sealed["cases"]] != cases(p):
        raise ValueError("incomplete calibration registry")
    profiles = {}
    for row in sealed["cases"]:
        case = row["case"]
        directory = root / "calibration" / case["name"]
        verify(directory, row["index_pin"])
        values = pinned(directory / "PROFILES.json", row["profiles_pin"])
        if set(values) != set(p["arms"]):
            raise ValueError("incomplete profiles")
        for arm, v in values.items():
            if v["source_pin"] != source_pin or v["fit_pin"] != fit_pin:
                raise ValueError("profile source binding mismatch")
            if v["model_identity"] != identity(models[case["name"]][arm]):
                raise ValueError("profile model mismatch")
            if not np.isfinite(v["alpha"]) or not 0 <= v["alpha"] <= 1:
                raise ValueError("invalid fixed calibration coefficient")
        profiles[case["name"]] = values
    return profiles, sealed
