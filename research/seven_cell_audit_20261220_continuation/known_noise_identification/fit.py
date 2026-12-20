"""One fixed seed shard, four amplitudes; no evaluation generator access."""

import struct
import traceback
from pathlib import Path

from . import correction, data
from .native_bridge import fit_call, open_fit, ordinary_model
from .study_io import (
    bump,
    clock,
    elapsed,
    file_row,
    list_files,
    require,
    write,
    write_bytes,
)


def coefficients_bytes(value):
    values = value["coefficients_q8"]
    require(
        type(values) is list
        and len(values) == 2
        and all(type(x) is int for x in values)
        and 64 <= values[0] <= 512
        and -768 <= values[1] <= 768,
        "full bounded Q8 parameter pair",
    )
    return struct.pack("<Hh", *values)


def fit_seed(root, protocol, seed, source_pin, cost):
    require(seed in protocol["seed_indices"], "predeclared seed")
    folder = Path(root) / "fit" / ("seed-" + str(seed))
    folder.mkdir(parents=True, exist_ok=False)
    prior, cases, failed = list(protocol["source_q8"]), [], []
    clean = data.training(protocol, seed, cost)
    write(folder / "CLEAN_AND_SIGNS.json", clean)
    native = open_fit(root, protocol, folder / "NATIVE_TRACE.jsonl")
    try:
        for amplitude in protocol["amplitudes_q24"]:
            case = folder / ("A-" + str(amplitude))
            case.mkdir()
            started = clock()
            record = {
                "seed": seed,
                "amplitude_q24": amplitude,
                "source_pin": source_pin,
                "status": "FAIL",
            }
            try:
                rows = data.noisy(clean, amplitude, cost)
                write(case / "OBSERVATIONS.json", rows)
                result, statistics = fit_call(
                    native, rows, prior, cost, f"seed={seed}/A={amplitude}"
                )
                write(case / "NATIVE_RESULT.json", result)
                arms = {
                    "ordinary_native_ls": ordinary_model(statistics, prior, cost),
                    "known_noise_host_correction": correction.corrected(
                        statistics, rows, amplitude, prior, cost
                    ),
                    "instrument_u_host": correction.instrument(rows, prior, cost),
                    "old_source": {
                        "coefficients_q8": prior,
                        "disposition": "fixed_prior",
                    },
                    "zero_output": {
                        "coefficients_q8": None,
                        "disposition": "fixed_zero",
                    },
                }
                if amplitude == 0:
                    require(
                        arms["ordinary_native_ls"]["coefficients_q8"]
                        == arms["known_noise_host_correction"]["coefficients_q8"],
                        "zero-noise functional equivalence",
                    )
                for arm, model in arms.items():
                    if model["coefficients_q8"] is not None:
                        write_bytes(case / (arm + ".bin"), coefficients_bytes(model))
                write(case / "MODELS.json", arms)
                record.update(status="PASS", arms=list(arms))
            except Exception:  # noqa: BLE001 -- retain each failed case, then fail the shard.
                record["error"] = traceback.format_exc()
                failed.append(amplitude)
            finally:
                record["runtime"] = elapsed(started)
                write(case / "CASE_RESULT.json", record)
                index = {
                    "schema": "hepta.known-noise.case-index.v1",
                    "seed": seed,
                    "amplitude_q24": amplitude,
                    "source_pin": source_pin,
                    "status": record["status"],
                    "files": list_files(case),
                }
                write(case / "INDEX.json", index)
                cases.append(file_row(Path(root), case / "INDEX.json"))
                bump(cost, "fit_cases_attempted")
    finally:
        native.close()
    result = {
        "schema": "hepta.known-noise.seed-fit.v1",
        "source_pin": source_pin,
        "seed": seed,
        "status": "FAIL" if failed else "PASS",
        "failed_amplitudes": failed,
        "cases": cases,
        "files": list_files(folder),
    }
    write(folder / "SEED_RESULT.json", result)
    require(not failed, "failed cases retained; no complete-fit seal is permitted")
    return file_row(root, folder / "SEED_RESULT.json")
