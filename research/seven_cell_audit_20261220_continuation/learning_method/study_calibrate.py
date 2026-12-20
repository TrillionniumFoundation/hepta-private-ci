"""Calibration labels are released only after all externally pinned fits restore."""

import hashlib
import json
from pathlib import Path

import numpy as np
from calibration_core import fit_alpha
from study_data import make_panel, retain_panel
from study_fit import load_candidates
from study_io import (
    add,
    cases,
    cost_scope,
    finish,
    pinned,
    read,
    save_arrays,
    seal_directory,
    sha,
    verify_directory,
    write,
)
from study_models import ARMS, margin, model_identity, panel_features


def profile_identity(model_id, alpha, panels, candidate_pin, protocol_pin):
    value = {
        "schema": "hepta.macro-calibrated-profile.v1",
        "model_identity": model_id,
        "alpha": alpha,
        "panels": panels,
        "candidate_pin": candidate_pin,
        "protocol_pin": protocol_pin,
        "scope": "prediction-only; no owner qualification",
    }
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def calibrate(root, p, source_pin, candidate_pin, start, costs):
    root = Path(root)
    restored, _candidates = load_candidates(root, p, source_pin, candidate_pin, costs)
    # Entire registry restored before the first calibration label.
    output = root / "calibration"
    output.mkdir(exist_ok=False)
    results = []
    for case in cases(p):
        directory = output / case["name"]
        directory.mkdir()
        with cost_scope(costs, "casework") as local:
            descriptors, panels = [], []
            for task in (0, 1):
                data = make_panel(p, case, "old", task, 7, 64, clock=9)
                descriptors.append(
                    retain_panel(directory / "panels", f"task{task}", data)
                )
                panels.append(data)
            combined = {
                key: np.concatenate([v[key] for v in panels])
                for key in ("features", "episodes", "labels")
            }
            add(
                local,
                "information",
                {"calibration_label_rows": 128, "panel_generation_calls": 2},
            )
            features = panel_features(combined, local, "calibration_features")
            profiles, raw = {}, {}
            for arm in ARMS:
                model = restored[case["name"]][arm]
                raw[arm] = margin(model, combined, features, local, "prediction_" + arm)
                fit = fit_alpha(raw[arm], combined["labels"], 64, local, "alpha_" + arm)
                alpha = fit["alpha"]
                identity = profile_identity(
                    model_identity(model),
                    alpha,
                    descriptors,
                    candidate_pin,
                    sha(root / "PROTOCOL.json"),
                )
                profiles[arm] = {
                    "alpha": alpha,
                    "model_identity": model_identity(model),
                    "identity": identity,
                    "calibration": fit,
                }
            prediction_pin = save_arrays(
                directory / "RAW_MARGINS.npz", labels=combined["labels"], **raw
            )
            write(directory / "PROFILES.json", profiles)
            summary = {
                arm: {key: row[key] for key in ("alpha", "model_identity", "identity")}
                for arm, row in profiles.items()
            }
            record = {
                "case": case,
                "source_pin": source_pin,
                "candidate_pin": candidate_pin,
                "panels": descriptors,
                "raw_margins_sha256": prediction_pin,
                "profiles": summary,
                "costs": local,
                "status": "completed",
            }
            write(directory / "RECORD.json", record)
            index_pin = seal_directory(directory)
            results.append(
                {
                    "case": case,
                    "index_sha256": index_pin,
                    "record_sha256": sha(directory / "RECORD.json"),
                    "profiles": summary,
                }
            )
    body = {
        "schema": "hepta.macro-replay-calibration.v1",
        "status": "completed",
        "cases": results,
        "candidate_pin": candidate_pin,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "fixture": bool(p.get("fixture_mode")),
        "confirmation_data_generated": False,
        "data_release_barrier": "all declared source/candidate/optimizer states restored first",
        "scope": "standalone prediction profiles; raw owner guards are not inherited",
    }
    return finish(root, source_pin, "CALIBRATION_SEAL.json", body, start, costs)


def load_profiles(root, p, source_pin, candidate_pin, calibration_pin, models, costs):
    root = Path(root)
    seal = pinned(root / "CALIBRATION_SEAL.json", calibration_pin)
    registry = cases(p)
    if (
        seal["source_pin"] != source_pin
        or seal["candidate_pin"] != candidate_pin
        or seal["protocol_sha256"] != sha(root / "PROTOCOL.json")
        or [r["case"] for r in seal["cases"]] != registry
        or seal["status"] != "completed"
    ):
        raise ValueError("complete externally pinned calibration set differs")
    profiles = {}
    for case, row in zip(registry, seal["cases"], strict=True):
        directory = root / "calibration" / case["name"]
        verify_directory(directory, row["index_sha256"], costs)
        if sha(directory / "RECORD.json") != row["record_sha256"]:
            raise ValueError("calibration record differs from external seal")
        record = read(directory / "RECORD.json")
        values = read(directory / "PROFILES.json")
        if (
            set(values) != set(ARMS)
            or record["profiles"] != row["profiles"]
            or record["source_pin"] != source_pin
            or record["candidate_pin"] != candidate_pin
            or record["case"] != case
        ):
            raise ValueError("complete calibration arm/case set differs")
        for arm, profile in values.items():
            alpha = profile["alpha"]
            model_id = model_identity(models[case["name"]][arm])
            identity = profile_identity(
                model_id,
                alpha,
                record["panels"],
                candidate_pin,
                sha(root / "PROTOCOL.json"),
            )
            if (
                not isinstance(alpha, (int, float))
                or not np.isfinite(alpha)
                or not 0 <= alpha <= 1
                or profile["model_identity"] != model_id
                or profile["identity"] != identity
                or profile["calibration"]["alpha"] != alpha
                or row["profiles"][arm]
                != {
                    key: profile[key] for key in ("alpha", "model_identity", "identity")
                }
            ):
                raise ValueError("restored scalar profile/model binding differs")
        profiles[case["name"]] = values
    return profiles, seal
