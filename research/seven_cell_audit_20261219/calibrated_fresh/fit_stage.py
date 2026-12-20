"""Unchanged raw fit/selection plus separately retained historical replay."""

import platform
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from hepta_cells.coupled_study import fit_case
from replay_model import fit_replay
from study_evidence import (
    case_name,
    clock,
    complete_cases,
    elapsed,
    failure,
    finish_seal,
    keys,
    protocol,
    sha,
    sources,
    write_json,
)


def fit(protocol_path, output, workers):
    start = clock()
    p, manifest, meter = protocol(protocol_path), sources(), {}
    if workers not in (1, 2):
        raise ValueError("one or two bounded case workers required")
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    (output / "replay").mkdir()
    write_json(output / "PROTOCOL.json", p)
    write_json(output / "SOURCE.json", manifest)
    lock = threading.Lock()
    try:

        def run_case(key):
            case_start = clock()
            seed, rho = key
            name = case_name(seed, rho)
            raw = fit_case(p["base_fit_protocol"], seed, rho, output / "raw" / name)
            replay = fit_replay(output / "replay" / name, output / "raw" / name, raw, p)
            counters = {"raw_shared_" + k: v for k, v in raw["shared_costs"].items()}
            for arm, result in raw["arms"].items():
                counters.update(
                    {"raw_" + arm + "_" + k: v for k, v in result["costs"].items()}
                )
            counters.update(replay["costs"])
            with lock:
                for k, v in counters.items():
                    meter[k] = meter.get(k, 0) + v
            return {
                "seed": seed,
                "rho": rho,
                "raw": raw,
                "replay": replay,
                "timing": elapsed(case_start),
            }

        with ThreadPoolExecutor(max_workers=workers) as executor:
            records = list(executor.map(run_case, keys(p)))
        complete_cases(records, p)
        if list(output.rglob("calibration*.npz")) or list(
            output.rglob("confirmation*.npz")
        ):
            raise ValueError(
                "later-stage labels were generated during candidate fitting"
            )
        body = {
            "schema": "hepta.calibrated-candidates.v1",
            "status": "FITTED_WITHOUT_CALIBRATION",
            "protocol_sha256": sha(output / "PROTOCOL.json"),
            "cases": records,
            "calibration_generated": False,
            "confirmation_generated": False,
            "workers": workers,
            "costs": meter,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "cpu_scope": "global process-clock span; do not sum overlapping case/arm process times",
        }
        finish_seal(output, "CANDIDATE_SEAL.json", body, start, manifest)
        return body
    except Exception as error:
        failure(output, "fit", start, error, meter)
        raise
