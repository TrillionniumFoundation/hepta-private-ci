"""Release a separate Gaussian calibration panel after the caller pins all fits."""

import numpy as np
from calibration_core import charge, fit_alpha
from hepta_cells.joint_continual_evidence_v2 import PanelArchive
from hepta_cells.joint_continual_support import ROLES, panel
from study_evidence import (
    case_name,
    clock,
    complete_cases,
    elapsed,
    failure,
    finish_seal,
    save_arrays,
    seal_fit,
    sha,
    write_json,
)
from study_models import load_candidates, predict


def calibrate_case(root, loaded, p, candidate_pin):
    start, meter = clock(), {}
    root.mkdir()
    base, spec = p["base_fit_protocol"], p["calibration"]
    release, batch = spec["logical_release_clock"], spec["batch"]
    if release < batch + base["feedback_delay_batches"]:
        raise ValueError("calibration labels have not been logically released")
    archive, panels, namespaces, names = (
        PanelArchive(root / "panels", base, "postseal"),
        [],
        [],
        [],
    )
    for task in spec["task_indices"]:
        data = panel(
            base,
            loaded["seed"],
            loaded["rho"],
            task,
            batch,
            spec["generator_role"],
            spec["rows_per_task"],
            family=0,
            clock=release,
        )
        name = "calibration-task" + str(task)
        archive.retain(
            name,
            data,
            logical_tick=release,
            arm="all-five-shared",
            sealed_sha256=candidate_pin,
        )
        names.append(name)
        panels.append(data)
        namespaces.append(
            [
                loaded["seed"],
                loaded["rho"],
                task,
                batch,
                ROLES[spec["generator_role"]],
                0,
            ]
        )
        charge(
            meter,
            "calibration_data",
            generated_panels=1,
            newly_revealed_labels=len(data["labels"]),
        )
    index = archive.finish(names)
    pooled = {
        key: np.concatenate([row[key] for row in panels])
        for key in ("features", "episodes", "labels")
    }
    raw, parameters = {}, {}
    for arm in p["prediction_arms"]:
        raw[arm] = predict(loaded, arm, pooled, p, meter, "calibration_forward_" + arm)
        parameters[arm] = fit_alpha(
            raw[arm],
            pooled["labels"],
            spec["interior_bisection_maximum"],
            meter,
            "calibration_fit_" + arm,
        )
    save_arrays(root / "MARGINS.npz", labels=pooled["labels"], **raw)
    record = {
        "seed": loaded["seed"],
        "rho": loaded["rho"],
        "model_identities": loaded["identities"],
        "candidate_seal_sha256": candidate_pin,
        "parameters": parameters,
        "panels_index_sha256": index["sha256"],
        "margins_sha256": sha(root / "MARGINS.npz"),
        "semantic_role": "calibration",
        "generator_role": spec["generator_role"],
        "logical_release_clock": release,
        "rng_namespaces": namespaces,
        "rng_stream_suffixes": {"inputs": 0, "label_uniforms": 1},
        "scope": spec["adoption_scope"],
        "costs": meter,
        "timing": elapsed(start),
    }
    write_json(root / "CALIBRATION.json", record)
    record["fit_sha256"] = seal_fit(root)
    return record


def calibrate(output, candidate_pin):
    start, meter = clock(), {}
    root = output / "calibration"
    root.mkdir(exist_ok=False)
    try:
        p, candidates, loaded = load_candidates(output, candidate_pin, meter)
        records = []
        for row in loaded:
            record = calibrate_case(
                root / case_name(row["seed"], row["rho"]), row, p, candidate_pin
            )
            records.append(record)
            for k, v in record["costs"].items():
                meter[k] = meter.get(k, 0) + v
        complete_cases(records, p)
        if sha(output / "CANDIDATE_SEAL.json") != candidate_pin or list(
            root.rglob("confirmation*.npz")
        ):
            raise ValueError(
                "candidate pin changed or confirmation was opened during calibration"
            )
        body = {
            "schema": "hepta.calibration-seal.v1",
            "status": "CALIBRATED_WITHOUT_CONFIRMATION",
            "candidate_seal_sha256": candidate_pin,
            "protocol_sha256": candidates["protocol_sha256"],
            "cases": records,
            "confirmation_generated": False,
            "costs": meter,
            "scope": p["calibration"]["adoption_scope"],
        }
        finish_seal(output, "CALIBRATION_SEAL.json", body, start, candidates["source"])
        return body
    except Exception as error:
        failure(output, "calibrate", start, error, meter)
        raise
