"""Validate every calibration profile before generating confirmation labels."""

import json

import numpy as np
from study_evidence import (
    case_name,
    complete_cases,
    pinned,
    sha,
    sources,
    verify_directory,
)


def load_calibration(output, p, loaded, candidate_pin, calibration_pin, meter):
    seal = pinned(output / "CALIBRATION_SEAL.json", calibration_pin)
    if (
        seal["schema"] != "hepta.calibration-seal.v1"
        or seal["status"] != "CALIBRATED_WITHOUT_CONFIRMATION"
        or seal["confirmation_generated"] is not False
        or seal["candidate_seal_sha256"] != candidate_pin
        or seal["protocol_sha256"] != sha(output / "PROTOCOL.json")
        or seal["source"] != sources()
        or (output / "FAILED_calibrate.json").exists()
    ):
        raise ValueError(
            "calibration source, protocol, candidate pin or completion differs"
        )
    complete_cases(seal["cases"], p)
    models = {(row["seed"], row["rho"]): row for row in loaded}
    result = {}
    for row in seal["cases"]:
        key = row["seed"], row["rho"]
        root = output / "calibration" / case_name(*key)
        verify_directory(root, row["fit_sha256"], meter)
        if json.loads((root / "CALIBRATION.json").read_text()) != {
            k: v for k, v in row.items() if k != "fit_sha256"
        }:
            raise ValueError(
                "calibration record differs from its externally pinned seal"
            )
        if (
            row["model_identities"] != models[key]["identities"]
            or row["candidate_seal_sha256"] != candidate_pin
            or set(row["parameters"]) != set(p["prediction_arms"])
            or row["semantic_role"] != "calibration"
            or row["generator_role"] != p["calibration"]["generator_role"]
            or row["logical_release_clock"] != p["calibration"]["logical_release_clock"]
        ):
            raise ValueError(
                "calibration profile is bound to another model or label release"
            )
        for parameters in row["parameters"].values():
            alpha = parameters["alpha"]
            if (
                type(alpha) is not float
                or not np.isfinite(alpha)
                or not 0 <= alpha <= 1
            ):
                raise ValueError("the frozen alpha is outside its profile")
        result[key] = row
    return seal, result
