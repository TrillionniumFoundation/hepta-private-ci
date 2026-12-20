"""Cold post-calibration scoring with raw, calibrated and uniform outputs."""

import numpy as np
from calibration_core import charge, metrics
from confirmation_evidence import load_calibration
from hepta_cells.component_types import digest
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
from study_reporting import aggregate, mean_scores


def confirm_case(root, loaded, calibration, p, calibration_pin):
    start, meter = clock(), {}
    root.mkdir()
    base, spec = p["base_fit_protocol"], p["confirmation"]
    release = spec["logical_release_clock"]
    if release < spec["batch"] + base["feedback_delay_batches"]:
        raise ValueError("confirmation labels have not been logically released")
    archive = PanelArchive(root / "panels", base, "postseal")
    saved, panels, names, namespaces = {}, [], [], []
    profiles = {}
    for arm in p["prediction_arms"]:
        alpha = calibration["parameters"][arm]["alpha"]
        profiles[arm] = {
            "raw_identity": loaded["identities"][arm],
            "alpha": alpha,
            "calibration_case_sha256": calibration["fit_sha256"],
        }
        profiles[arm]["profile_identity"] = digest(profiles[arm])
        saved["raw_" + arm], saved["calibrated_" + arm] = [], []
    saved.update(labels=[], tasks=[], families=[], uniform=[])
    for task in spec["tasks"]:
        for family in spec["families"]:
            data = panel(
                base,
                loaded["seed"],
                loaded["rho"],
                task,
                spec["batch"],
                spec["generator_role"],
                spec["rows_per_panel"],
                family=family,
                clock=release,
                sealed=True,
            )
            name = f"confirmation-task{task}-family{family}"
            archive.retain(
                name,
                data,
                logical_tick=release,
                arm="all-five-shared",
                sealed_sha256=calibration_pin,
            )
            names.append(name)
            namespaces.append(
                [
                    loaded["seed"],
                    loaded["rho"],
                    task,
                    spec["batch"],
                    ROLES[spec["generator_role"]],
                    family,
                ]
            )
            labels, n = data["labels"], len(data["labels"])
            charge(
                meter, "confirmation_data", generated_panels=1, newly_revealed_labels=n
            )
            uniform = np.zeros(n)
            scored = {
                "task": task,
                "family": family,
                "rows": n,
                "arms": {},
                "uniform": metrics(
                    uniform, labels, meter, "confirmation_metrics_uniform"
                ),
            }
            saved["labels"].append(labels)
            saved["tasks"].append(np.full(n, task, dtype=np.int64))
            saved["families"].append(np.full(n, family, dtype=np.int64))
            saved["uniform"].append(uniform)
            for arm in p["prediction_arms"]:
                raw = predict(
                    loaded, arm, data, p, meter, "confirmation_forward_" + arm
                )
                calibrated = profiles[arm]["alpha"] * raw
                charge(
                    meter,
                    "confirmation_scale_" + arm,
                    scalar_multiplications=n,
                    applied_rows=n,
                )
                scored["arms"][arm] = {
                    "raw": metrics(
                        raw, labels, meter, "confirmation_metrics_raw_" + arm
                    ),
                    "calibrated": metrics(
                        calibrated,
                        labels,
                        meter,
                        "confirmation_metrics_calibrated_" + arm,
                    ),
                }
                saved["raw_" + arm].append(raw)
                saved["calibrated_" + arm].append(calibrated)
            panels.append(scored)
    index = archive.finish(names)
    arrays = {k: np.concatenate(values) for k, values in saved.items()}
    save_arrays(root / "PREDICTIONS.npz", **arrays)
    arms = {
        arm: {
            version: mean_scores(
                [row["arms"][arm][version] for row in panels], meter, "case_aggregation"
            )
            for version in ("raw", "calibrated")
        }
        for arm in p["prediction_arms"]
    }
    record = {
        "seed": loaded["seed"],
        "rho": loaded["rho"],
        "profiles": profiles,
        "arms": arms,
        "uniform": mean_scores(
            [row["uniform"] for row in panels], meter, "case_aggregation"
        ),
        "panels": panels,
        "panels_index_sha256": index["sha256"],
        "predictions_sha256": sha(root / "PREDICTIONS.npz"),
        "rng_namespaces": namespaces,
        "calibration_seal_sha256": calibration_pin,
        "logical_release_clock": release,
        "costs": meter,
        "timing": elapsed(start),
    }
    write_json(root / "RESULT.json", record)
    record["fit_sha256"] = seal_fit(root)
    return record, arrays


def confirm(output, candidate_pin, calibration_pin):
    start, meter = clock(), {}
    root = output / "confirmation"
    root.mkdir(exist_ok=False)
    try:
        p, candidates, loaded = load_candidates(output, candidate_pin, meter)
        calibrated, profiles = load_calibration(
            output, p, loaded, candidate_pin, calibration_pin, meter
        )
        records, retained = [], {}
        for row in loaded:
            key = row["seed"], row["rho"]
            record, arrays = confirm_case(
                root / case_name(*key), row, profiles[key], p, calibration_pin
            )
            records.append(record)
            retained[key] = arrays
            for k, v in record["costs"].items():
                meter[k] = meter.get(k, 0) + v
        complete_cases(records, p)
        summary = aggregate(records, retained, p, meter)
        if (
            sha(output / "CANDIDATE_SEAL.json") != candidate_pin
            or sha(output / "CALIBRATION_SEAL.json") != calibration_pin
        ):
            raise ValueError("an external stage pin changed during confirmation")
        body = {
            "schema": "hepta.calibrated-result.v1",
            "status": "CONFIRMED",
            "candidate_seal_sha256": candidate_pin,
            "calibration_seal_sha256": calibration_pin,
            "protocol_sha256": candidates["protocol_sha256"],
            "cases": records,
            **summary,
            "costs": meter,
            "earlier_stage_costs": {
                "fit": candidates["costs"],
                "calibration": calibrated["costs"],
            },
            "earlier_stage_timings": {
                "fit": candidates["timing"],
                "calibration": calibrated["timing"],
            },
            "inference": p["inference"],
            "scope": p["scope"],
            "adoption_scope": p["calibration"]["adoption_scope"],
        }
        finish_seal(output, "RESULT.json", body, start, candidates["source"])
        return body
    except Exception as error:
        failure(output, "confirm", start, error, meter)
        raise
