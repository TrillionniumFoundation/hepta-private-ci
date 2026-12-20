"""Fixed profile selection, with old provenance and new runtime pins separated."""

import shutil
from pathlib import Path

import numpy as np
from artifacts import pinned, read, sha
from hepta_cells.coupled_study import restore
from hepta_cells.joint_continual_evidence_v2 import save_model_pair, verify_fit
from hepta_cells.joint_continual_support import initial_pair
from hepta_cells.semantic import LocalHead, SemanticCell
from hepta_cells.semantic_component import SemanticComponent, semantic_bundle


def original_sources(tree, record):
    """Check the unchanged original frozen tree, not the extended owner tree."""
    tree = Path(tree)
    for name, expected in record.items():
        if name.startswith("scripts/"):
            path = tree / name
        elif (
            name.startswith("calibrated_fresh/")
            or name == "coupled_fresh_protocol.json"
        ):
            path = tree / "research/seven_cell_audit_20261219" / name
        else:
            raise ValueError("unknown original study source path")
        if not path.resolve().is_relative_to(tree.resolve()) or sha(path) != expected:
            raise ValueError("original source provenance differs: " + name)


def create_source(root, p, mode, study=None, original_tree=None):
    destination = root / "models"
    if mode in ("fixture", "fixture-hold"):
        spec = p[mode]
        base, seed = {"hidden_dim": 6, "episode_length": 6}, spec["source_seed"]
        mem, pred = initial_pair(base, seed)
        weights = np.zeros((11, 2))
        weights[0, 1] = 4.0
        cell = SemanticCell(
            "mem",
            mem._cell.binding,
            LocalHead(weights, np.zeros(2)),
            mem._cell.objective,
        )
        pair = (
            SemanticComponent(
                mem._pool, cell, semantic_bundle(cell, "calibration-fixture:mem")
            ),
            pred,
        )
        row = save_model_pair(destination, "source", pair)
        origin = {"kind": "predeclared-functional-fixture", "alpha_fitted": False}
        if mode == "fixture-hold":
            origin["purpose"] = "selected-candidate-HOLD functional branch"
        alpha = spec["candidate_alpha"]
    elif mode == "import":
        spec, study = p["import"], Path(study)
        candidate = pinned(study / "CANDIDATE_SEAL.json", spec["candidate_seal_sha256"])
        calibrated = pinned(
            study / "CALIBRATION_SEAL.json", spec["calibration_seal_sha256"]
        )
        if (
            candidate["status"] != "FITTED_WITHOUT_CALIBRATION"
            or calibrated["status"] != "CALIBRATED_WITHOUT_CONFIRMATION"
            or calibrated["candidate_seal_sha256"] != spec["candidate_seal_sha256"]
            or candidate["source"] != calibrated["source"]
            or sha(study / "PROTOCOL.json") != candidate["protocol_sha256"]
            or candidate["protocol_sha256"] != calibrated["protocol_sha256"]
        ):
            raise ValueError("original stage scope or protocol differs")
        original_sources(original_tree, candidate["source"])
        key = spec["seed"], spec["rho_index"]
        matches = [r for r in candidate["cases"] if (r["seed"], r["rho"]) == key]
        cmatches = [r for r in calibrated["cases"] if (r["seed"], r["rho"]) == key]
        if len(matches) != 1 or len(cmatches) != 1:
            raise ValueError("the fixed import case is missing or duplicated")
        raw, calibration = matches[0]["raw"], cmatches[0]
        raw_root, cal_root = (
            study / kind / f"{key[0]}-{key[1]}" for kind in ("raw", "calibration")
        )
        for path, pin in (
            (raw_root, raw["fit_sha256"]),
            (cal_root, calibration["fit_sha256"]),
        ):
            verify_fit({"root": path, "fit_evidence_sha256": pin})
        if read(cal_root / "CALIBRATION.json") != {
            k: v for k, v in calibration.items() if k != "fit_sha256"
        }:
            raise ValueError("fixed alpha record differs from its seal")
        selected = [r for r in raw["models"] if r["name"] == spec["arm"] + "-selected"]
        if (
            len(selected) != 1
            or selected[0]["identities"] != calibration["model_identities"][spec["arm"]]
        ):
            raise ValueError("fixed alpha refers to another source combination")
        base, seed = read(study / "PROTOCOL.json")["base_fit_protocol"], spec["seed"]
        pair = restore(raw_root / "models", selected[0], base, seed)
        destination.mkdir()
        row = dict(selected[0], name="source")
        for kind in ("mem", "pred"):
            shutil.copyfile(
                raw_root / "models" / (selected[0]["name"] + "-" + kind + ".npz"),
                destination / ("source-" + kind + ".npz"),
            )
        alpha = calibration["parameters"][spec["arm"]]["alpha"]
        origin = {
            "kind": "fixed-existing-research-profile",
            "case": list(key),
            "arm": spec["arm"],
            "candidate_seal_sha256": spec["candidate_seal_sha256"],
            "calibration_seal_sha256": spec["calibration_seal_sha256"],
            "calibration_case_sha256": calibration["fit_sha256"],
            "alpha_fitted": False,
            "original_sources_verified": len(candidate["source"]),
            "previous_owner_qualification_inherited": False,
            "confirmation_opened": False,
        }
    else:
        raise ValueError("unknown source import mode")
    return (
        pair,
        {"seed": seed, "base": base, "model": row, "origin": origin},
        float(alpha),
    )
