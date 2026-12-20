"""A separately sealed ordinary replay logistic model, without owner adoption."""

import hashlib
import json

import numpy as np
from calibration_core import charge, fit_linear
from hepta_cells.component_types import digest
from study_evidence import (
    clock,
    elapsed,
    failure,
    save_arrays,
    seal_fit,
    sha,
    verify_directory,
    write_json,
)


def identity(beta, specification, inputs):
    return digest(
        {
            "profile": "context-episode-replay-logistic-v1",
            "specification": specification,
            "weights_sha256": hashlib.sha256(
                np.ascontiguousarray(beta).tobytes()
            ).hexdigest(),
            "training_inputs": inputs,
        }
    )


def fit_replay(root, raw_root, raw_record, p):
    start, meter = clock(), {}
    root.mkdir()
    try:
        verify_directory(raw_root, raw_record["fit_sha256"], meter)
        panel_index = json.loads((raw_root / "fit-panels" / "INDEX.json").read_text())
        indexed = {row["name"]: row for row in panel_index["panels"]}
        inputs, episodes, labels = [], [], []
        expected = [("warmup", 64, 0, "warmup", None), ("train", 24, 1, "train", 2)]
        for name, count, task, role, release in expected:
            row, path = indexed[name], raw_root / "fit-panels" / (name + ".npz")
            if (
                row["metadata"]
                != {"role": role, "task": task, "batch": 0, "clock": release}
                or sha(path) != row["sha256"]
            ):
                raise ValueError(
                    "replay may access only the original warmup and released training labels"
                )
            with np.load(path, allow_pickle=False) as saved:
                x, y = saved["episodes"], saved["labels"]
                if x.shape != (count, 6, 5) or y.shape != (count,):
                    raise ValueError("the frozen replay row count differs")
                episodes.append(x)
                labels.append(y)
            inputs.append(
                {
                    "name": name,
                    "rows": count,
                    "sha256": row["sha256"],
                    "content_digest": row["content_digest"],
                    "metadata": row["metadata"],
                }
            )
            charge(
                meter,
                "replay_data",
                original_label_rows_read=count,
                panel_files_read=1,
                historical_label_rows_revisited=count if name == "warmup" else 0,
            )
        beta, training = fit_linear(
            np.concatenate(episodes),
            np.concatenate(labels),
            p["linear_baseline"],
            meter,
        )
        path = root / "PARAMETERS.npz"
        save_arrays(path, beta=beta)
        model = {
            "schema": "hepta.replay-logistic-model.v1",
            "specification": p["linear_baseline"],
            "inputs": inputs,
            "checkpoint_sha256": sha(path),
            "parameters": len(beta),
            "identity": identity(beta, p["linear_baseline"], inputs),
        }
        write_json(root / "MODEL.json", model)
        charge(
            meter,
            "replay_checkpoint",
            files_written=1,
            bytes_written=path.stat().st_size,
        )
        record = {
            "seed": raw_record["seed"],
            "rho": raw_record["rho"],
            "model_identity": model["identity"],
            "raw_fit_sha256": raw_record["fit_sha256"],
            "training": training,
            "inputs": inputs,
            "costs": meter,
            "timing": elapsed(start),
            "scope": "88 retained labels with historical replay; extra access and compute, no owner qualification",
        }
        write_json(root / "FIT.json", record)
        record["fit_sha256"] = seal_fit(root)
        return record
    except Exception as error:
        failure(root, "replay_fit", start, error, meter)
        raise


def restore_replay(root, record, p, meter):
    verify_directory(root, record["fit_sha256"], meter)
    stored = json.loads((root / "FIT.json").read_text())
    if stored != {k: v for k, v in record.items() if k != "fit_sha256"}:
        raise ValueError("replay fit record differs from the candidate seal")
    model = json.loads((root / "MODEL.json").read_text())
    path = root / "PARAMETERS.npz"
    if (
        model["specification"] != p["linear_baseline"]
        or sha(path) != model["checkpoint_sha256"]
    ):
        raise ValueError("replay model specification or checkpoint differs")
    with np.load(path, allow_pickle=False) as saved:
        if set(saved.files) != {"beta"}:
            raise ValueError("unexpected replay parameters")
        beta = saved["beta"].copy()
    if (
        beta.shape != (26,)
        or beta.dtype != np.float64
        or not np.isfinite(beta).all()
        or model["inputs"] != record["inputs"]
        or identity(beta, p["linear_baseline"], model["inputs"]) != model["identity"]
        or model["identity"] != record["model_identity"]
    ):
        raise ValueError("restored replay identity differs")
    beta.setflags(write=False)
    charge(
        meter,
        "restoration",
        replay_models=1,
        parameter_values=beta.size,
        checkpoint_files=1,
        checkpoint_bytes=path.stat().st_size,
    )
    return beta, model["identity"]
