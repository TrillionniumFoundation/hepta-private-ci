"""Restore all 32 already sealed fit cases and their original successful run lineage."""

import json
import struct
from pathlib import Path

from .migration_io import entries, require
from .stored_candidate import candidate_bytes, observations_bytes

CASE_FILES = {
    "CASE_RESULT.json",
    "MODELS.json",
    "NATIVE_RESULT.json",
    "OBSERVATIONS.json",
    "instrument_u_host.bin",
    "known_noise_host_correction.bin",
    "old_source.bin",
    "ordinary_native_ls.bin",
}


def restore_study(root, protocol, captured, cost):
    root, spec = Path(root), protocol["original_study"]
    loaded = {}
    for name, pin in spec["root_files"].items():
        loaded[name] = json.loads(captured.read(root / name, pin, "study/" + name))
    artifact = loaded["ARTIFACT_MANIFEST.json"]
    require(
        artifact["stage_status"] == "PASS"
        and artifact["source_pin"] == spec["source_pin"],
        "original artifact status",
    )
    table = entries(artifact["files"])
    for name, pin in spec["root_files"].items():
        if name != "ARTIFACT_MANIFEST.json":
            require(
                table[name]["sha256"] == pin, "original artifact/root pin agreement"
            )
    original, seal, result = (
        loaded["PROTOCOL.json"],
        loaded["FIT_SEAL.json"],
        loaded["RESULT.json"],
    )
    require(
        original["schema"] == "hepta.known-noise-identification.v1"
        and original["seed_indices"] == protocol["seed_indices"]
        and original["amplitudes_q24"] == protocol["amplitudes_q24"]
        and original["source_q8"] == protocol["prior_q8"]
        and original["training"]["triples_per_seed"] == protocol["rows_per_case"]
        and original["case_count"] == protocol["case_count"],
        "unchanged original case domain",
    )
    require(
        seal["schema"] == "hepta.known-noise.fit-seal.v1"
        and seal["case_count"] == protocol["case_count"]
        and seal["source_pin"] == spec["source_pin"]
        and seal["protocol_sha256"] == spec["root_files"]["PROTOCOL.json"]
        and seal["statistical_units"] == 8
        and seal["heldout_generated"] is False,
        "original complete pre-evaluation fit seal",
    )
    require(
        result["schema"] == "hepta.known-noise.result.v1"
        and result["status"] == "PASS"
        and result["source_pin"] == spec["source_pin"]
        and result["protocol_sha256"] == spec["root_files"]["PROTOCOL.json"]
        and result["external_fit_pin"] == spec["root_files"]["FIT_SEAL.json"],
        "original completed study references exact fit seal",
    )
    init = json.loads(captured.file_row(root, seal["init"], "study"))
    require(
        init["source_pin"] == spec["source_pin"]
        and init["protocol_sha256"] == seal["protocol_sha256"],
        "original initialization",
    )
    case_rows, run_rows = entries(seal["cases"]), entries(seal["seed_run_receipts"])
    expected_cases = [
        f"fit/seed-{seed}/A-{a}/INDEX.json"
        for seed in protocol["seed_indices"]
        for a in protocol["amplitudes_q24"]
    ]
    require(list(case_rows) == expected_cases, "all 32 cases in original frozen order")
    require(
        list(run_rows)
        == [f"runs/fit-seed-{seed}/RUN.json" for seed in protocol["seed_indices"]],
        "all eight fit receipts",
    )

    def read_row(row):
        require(
            table[row["path"]] == row, "fit seal / final artifact manifest agreement"
        )
        return captured.file_row(root, row, "study")

    seed_files = {}
    for seed in protocol["seed_indices"]:
        run = json.loads(read_row(run_rows[f"runs/fit-seed-{seed}/RUN.json"]))
        require(
            run["schema"] == "hepta.known-noise.stage-run.v1"
            and run["status"] == "PASS"
            and run["stage"] == "fit"
            and run["seed_index"] == seed
            and run["source_pin"] == spec["source_pin"]
            and run["source_recheck_passed"] is True
            and run["error"] is None,
            "successful original fit process",
        )
        require(
            run["result"]["path"] == f"fit/seed-{seed}/SEED_RESULT.json",
            "fit result identity",
        )
        retained = json.loads(read_row(run["result"]))
        expected = [
            case_rows[f"fit/seed-{seed}/A-{a}/INDEX.json"]
            for a in protocol["amplitudes_q24"]
        ]
        require(
            retained["schema"] == "hepta.known-noise.seed-fit.v1"
            and retained["status"] == "PASS"
            and retained["seed"] == seed
            and retained["source_pin"] == spec["source_pin"]
            and retained["failed_amplitudes"] == []
            and retained["cases"] == expected,
            "complete original four-amplitude shard",
        )
        seed_files[seed] = entries(retained["files"])
        cost["original_run_receipts_restored"] += 1

    cases = []
    for seed in protocol["seed_indices"]:
        for amplitude in protocol["amplitudes_q24"]:
            prefix = f"fit/seed-{seed}/A-{amplitude}"
            index_row = case_rows[prefix + "/INDEX.json"]
            index = json.loads(read_row(index_row))
            require(
                index["schema"] == "hepta.known-noise.case-index.v1"
                and index["status"] == "PASS"
                and index["seed"] == seed
                and index["amplitude_q24"] == amplitude
                and index["source_pin"] == spec["source_pin"],
                "original case identity",
            )
            member_rows = entries(index["files"])
            require(set(member_rows) == CASE_FILES, "complete original case capsule")
            seed_index_row = dict(index_row, path=f"A-{amplitude}/INDEX.json")
            require(
                seed_files[seed][seed_index_row["path"]] == seed_index_row,
                "seed/case index binding",
            )
            members = {}
            for name, row in member_rows.items():
                seed_row = dict(row, path=f"A-{amplitude}/" + name)
                require(
                    seed_files[seed][seed_row["path"]] == seed_row,
                    "seed/case member binding",
                )
                absolute_row = dict(row, path=prefix + "/" + name)
                members[name] = read_row(absolute_row)
            record, models = (
                json.loads(members["CASE_RESULT.json"]),
                json.loads(members["MODELS.json"]),
            )
            require(
                record["status"] == "PASS"
                and record["seed"] == seed
                and record["amplitude_q24"] == amplitude
                and record["source_pin"] == spec["source_pin"]
                and record["arms"] == original["arms"]
                and set(models) == set(original["arms"]),
                "original complete candidate record",
            )
            rows = json.loads(members["OBSERVATIONS.json"])
            source = observations_bytes(rows, protocol["rows_per_case"], cost)
            expected, detail = candidate_bytes(
                models["instrument_u_host"],
                members["instrument_u_host.bin"],
                len(rows),
                protocol["prior_q8"],
            )
            cost["stored_candidate_encodings"] += 1
            cases.append(
                {
                    "seed": seed,
                    "amplitude_q24": amplitude,
                    "index_pin": index_row["sha256"],
                    "source": source,
                    "workspace": struct.pack(
                        "<QHhI", len(rows), *protocol["prior_q8"], 1
                    ),
                    "expected": expected,
                    "old_host_detail": detail,
                }
            )
            cost["case_capsules_restored"] += 1
    require(
        len(cases) == 32 and cost["observation_rows_packed"] == 4096,
        "complete migration input set",
    )
    return cases
