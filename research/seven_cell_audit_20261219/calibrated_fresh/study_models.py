"""Restore every sealed checkpoint before opening any later-stage label panel."""

import json

import numpy as np
from calibration_core import charge, features, linear_margin
from hepta_cells.coupled_study import restore
from hepta_cells.joint_continual_support import margins
from replay_model import restore_replay
from study_evidence import (
    case_name,
    complete_cases,
    pinned,
    protocol,
    sha,
    sources,
    verify_directory,
)


def load_candidates(output, expected, meter):
    seal = pinned(output / "CANDIDATE_SEAL.json", expected)
    p = protocol(output / "PROTOCOL.json")
    if (
        seal["schema"] != "hepta.calibrated-candidates.v1"
        or seal["status"] != "FITTED_WITHOUT_CALIBRATION"
        or seal["calibration_generated"] is not False
        or seal["confirmation_generated"] is not False
        or seal["protocol_sha256"] != sha(output / "PROTOCOL.json")
        or seal["source"] != sources()
        or (output / "FAILED_fit.json").exists()
    ):
        raise ValueError("candidate stage source, protocol or completion differs")
    complete_cases(seal["cases"], p)
    base = p["base_fit_protocol"]
    names = {"initial"} | {
        arm + "-" + kind for arm in base["arms"] for kind in ("candidate", "selected")
    }
    loaded = []
    for record in seal["cases"]:
        seed, rho = record["seed"], record["rho"]
        raw, replay = record["raw"], record["replay"]
        if any((row["seed"], row["rho"]) != (seed, rho) for row in (raw, replay)):
            raise ValueError("outer candidate case identity differs")
        root = output / "raw" / case_name(seed, rho)
        verify_directory(root, raw["fit_sha256"], meter)
        if json.loads((root / "FIT.json").read_text()) != {
            k: v for k, v in raw.items() if k != "fit_sha256"
        }:
            raise ValueError("raw fit record differs from the candidate seal")
        if (
            len(raw["models"]) != len(names)
            or {row["name"] for row in raw["models"]} != names
        ):
            raise ValueError("all seven original model-pair entries must be present")
        pairs = {}
        for row in raw["models"]:
            pairs[row["name"]] = restore(root / "models", row, base, seed)
            paths = [
                root / "models" / (row["name"] + "-" + kind + ".npz")
                for kind in ("mem", "pred")
            ]
            charge(
                meter,
                "restoration",
                raw_model_pairs=1,
                checkpoint_files=2,
                checkpoint_bytes=sum(path.stat().st_size for path in paths),
            )
        beta, replay_id = restore_replay(
            output / "replay" / case_name(seed, rho), replay, p, meter
        )
        if replay["raw_fit_sha256"] != raw["fit_sha256"]:
            raise ValueError("replay historical data belongs to another raw fit")
        models = {"frozen": pairs["initial"]}
        models.update({arm: pairs[arm + "-selected"] for arm in base["arms"]})
        identities = {
            arm: [component.identity.digest for component in pair]
            for arm, pair in models.items()
        }
        models["replay_logistic"], identities["replay_logistic"] = beta, replay_id
        loaded.append(
            {"seed": seed, "rho": rho, "models": models, "identities": identities}
        )
    return p, seal, loaded


def predict(loaded, arm, data, p, meter, scope):
    if arm == "replay_logistic":
        x = features(data["episodes"], meter, scope)
        return linear_margin(x, loaded["models"][arm], meter, scope)
    meter.setdefault(scope + "_dense_mac", 0)
    m, q = margins(loaded["models"][arm], data, p["base_fit_protocol"], meter, scope)
    result = m + q
    charge(
        meter,
        scope,
        mem_forward_calls=1,
        pred_forward_calls=1,
        prediction_rows=len(m),
        scalar_subtractions=2 * len(m),
        scalar_additions=len(m),
    )
    if not np.isfinite(result).all():
        raise ValueError("nonfinite sealed prediction")
    return result
