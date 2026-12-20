"""Initialization, complete-fit restoration and external seal boundaries."""

import struct
from pathlib import Path

from .fit import coefficients_bytes
from .study_io import (
    add_cost,
    bump,
    file_row,
    list_files,
    pinned,
    read,
    require,
    sha,
    verify_files,
    write,
    write_bytes,
)


def initialize(root, source, manifest, source_pin, protocol, args, cost):
    root, source = Path(root), Path(source)
    require(not (root / "INIT.json").exists(), "initialization already exists")
    libraries = root / "libraries"
    libraries.mkdir(exist_ok=False)
    for kind, build_path in (("ols", args.ols_build), ("forward", args.forward_build)):
        spec = protocol["libraries"][kind]
        build_path = Path(build_path).resolve()
        build = pinned(build_path / "BUILD_RESULT.json", spec["build_sha256"])
        require(
            build["status"] == "PASS"
            and build["library"] == spec["library_name"]
            and build["library_sha256"] == spec["library_sha256"],
            "successful pinned native build",
        )
        if kind == "ols":
            require(
                build["source_pin"] == spec["source_manifest_sha256"]
                and build["source_unchanged"] is True,
                "fixed OLS build source",
            )
            ols_manifest = pinned(args.ols_manifest, spec["source_manifest_sha256"])
            transport = ols_manifest["files"]["native_runtime.py"]
            require(
                transport["sha256"] == spec["runtime_sha256"],
                "build-qualified OLS transport",
            )
            write_bytes(
                libraries / "OLS_SOURCE_MANIFEST.json",
                Path(args.ols_manifest).read_bytes(),
            )
        artifact = build_path / spec["library_name"]
        require(
            sha(artifact) == spec["library_sha256"]
            and artifact.stat().st_size == build["library_bytes"],
            "actual native artifact",
        )
        write_bytes(libraries / spec["library_name"], artifact.read_bytes())
        write_bytes(
            libraries / (kind.upper() + "_BUILD_RESULT.json"),
            (build_path / "BUILD_RESULT.json").read_bytes(),
        )
        bump(cost, "native_library_bytes_copied", artifact.stat().st_size)
    write_bytes(root / "PROTOCOL.json", (source / "protocol.json").read_bytes())
    write_bytes(root / "SOURCE_MANIFEST.json", Path(manifest).read_bytes())
    files = list_files(libraries)
    files = [dict(row, path="libraries/" + row["path"]) for row in files]
    files += [
        file_row(root, root / name)
        for name in ("PROTOCOL.json", "SOURCE_MANIFEST.json")
    ]
    record = {
        "schema": "hepta.known-noise.init.v1",
        "source_pin": source_pin,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "files": files,
    }
    write(root / "INIT.json", record)
    return file_row(root, root / "INIT.json")


def load_init(root, protocol, source_pin):
    root = Path(root)
    init = read(root / "INIT.json")
    require(
        init["source_pin"] == source_pin
        and sha(root / "SOURCE_MANIFEST.json") == source_pin,
        "source binding changed",
    )
    require(
        read(root / "PROTOCOL.json") == protocol
        and sha(root / "PROTOCOL.json") == init["protocol_sha256"],
        "fixed protocol changed",
    )
    required = {
        "PROTOCOL.json",
        "SOURCE_MANIFEST.json",
        "libraries/OLS_SOURCE_MANIFEST.json",
        "libraries/OLS_BUILD_RESULT.json",
        "libraries/FORWARD_BUILD_RESULT.json",
    }
    required |= {
        "libraries/" + spec["library_name"] for spec in protocol["libraries"].values()
    }
    require(
        {row["path"] for row in init["files"]} == required,
        "complete library/input index",
    )
    verify_files(root, init["files"])
    for kind, spec in protocol["libraries"].items():
        require(
            sha(root / "libraries" / spec["library_name"]) == spec["library_sha256"]
            and sha(root / "libraries" / (kind.upper() + "_BUILD_RESULT.json"))
            == spec["build_sha256"],
            "fixed artifact binding",
        )
    return init


def restore_all(root, protocol, source_pin, cost):
    """No teacher, generator, native call, estimator or parameter changes."""
    root, models, case_rows, fit_cost = Path(root), {}, [], {}
    seed_receipts = []
    for seed in protocol["seed_indices"]:
        folder = root / "fit" / ("seed-" + str(seed))
        result_path = folder / "SEED_RESULT.json"
        result = read(result_path)
        require(
            result["status"] == "PASS"
            and result["source_pin"] == source_pin
            and result["seed"] == seed
            and not result["failed_amplitudes"],
            "every complete seed fit required",
        )
        verify_files(folder, result["files"])
        run_path = root / "runs" / ("fit-seed-" + str(seed)) / "RUN.json"
        run = read(run_path)
        require(
            run["status"] == "PASS"
            and run["stage"] == "fit"
            and run["source_pin"] == source_pin
            and run["seed_index"] == seed
            and run["result"] == file_row(root, result_path),
            "fit receipt differs from the original returned seed record",
        )
        add_cost(fit_cost, run["cost"])
        seed_receipts.append(file_row(root, run_path))
        expected_case_rows = []
        for amplitude in protocol["amplitudes_q24"]:
            case = folder / ("A-" + str(amplitude))
            case_index = read(case / "INDEX.json")
            require(
                case_index["status"] == "PASS"
                and case_index["seed"] == seed
                and case_index["amplitude_q24"] == amplitude
                and case_index["source_pin"] == source_pin,
                "case identity",
            )
            verify_files(case, case_index["files"])
            require(
                {row["path"] for row in case_index["files"]}
                == {
                    "OBSERVATIONS.json",
                    "NATIVE_RESULT.json",
                    "MODELS.json",
                    "CASE_RESULT.json",
                }
                | {name + ".bin" for name in protocol["arms"] if name != "zero_output"},
                "complete case artifact set",
            )
            values = read(case / "MODELS.json")
            require(set(values) == set(protocol["arms"]), "every declared arm")
            for arm, model in values.items():
                if arm == "zero_output":
                    require(model["coefficients_q8"] is None, "zero baseline")
                    continue
                raw = (case / (arm + ".bin")).read_bytes()
                require(raw == coefficients_bytes(model), "parameter byte identity")
                decoded = list(struct.unpack("<Hh", raw))
                require(decoded == model["coefficients_q8"], "independent decode")
                bump(cost, "restored_parameter_pairs")
            require(
                values["old_source"]["coefficients_q8"] == protocol["source_q8"],
                "fixed source prior",
            )
            if amplitude == 0:
                require(
                    values["ordinary_native_ls"]["coefficients_q8"]
                    == values["known_noise_host_correction"]["coefficients_q8"],
                    "zero-noise pair",
                )
            models[(seed, amplitude)] = values
            row = file_row(root, case / "INDEX.json")
            expected_case_rows.append(row)
            case_rows.append(row)
            bump(cost, "restored_cases")
        require(
            result["cases"] == expected_case_rows, "seed receipt case index pins differ"
        )
    require(len(models) == protocol["case_count"] == 32, "full 32-case barrier")
    return models, case_rows, seed_receipts, fit_cost


def seal_fit(root, protocol, source_pin, cost):
    load_init(root, protocol, source_pin)
    models, case_rows, seed_receipts, fit_cost = restore_all(
        root, protocol, source_pin, cost
    )
    seal = {
        "schema": "hepta.known-noise.fit-seal.v1",
        "source_pin": source_pin,
        "protocol_sha256": sha(Path(root) / "PROTOCOL.json"),
        "init": file_row(root, Path(root) / "INIT.json"),
        "case_count": len(models),
        "cases": case_rows,
        "seed_run_receipts": seed_receipts,
        "fit_cost": fit_cost,
        "statistical_units": 8,
        "heldout_generated": False,
    }
    write(Path(root) / "FIT_SEAL.json", seal)
    return file_row(root, Path(root) / "FIT_SEAL.json")


def load_sealed(root, protocol, source_pin, fit_pin, cost):
    root = Path(root)
    seal = pinned(root / "FIT_SEAL.json", fit_pin)
    require(
        seal["source_pin"] == source_pin
        and seal["case_count"] == 32
        and seal["protocol_sha256"] == sha(root / "PROTOCOL.json")
        and seal["heldout_generated"] is False,
        "externally sealed full fit",
    )
    load_init(root, protocol, source_pin)
    require(seal["init"] == file_row(root, root / "INIT.json"), "init pin")
    models, cases, receipts, fit_cost = restore_all(root, protocol, source_pin, cost)
    require(
        cases == seal["cases"]
        and receipts == seal["seed_run_receipts"]
        and fit_cost == seal["fit_cost"],
        "original complete fit receipt map",
    )
    run = read(root / "runs" / "seal" / "RUN.json")
    require(
        run["status"] == "PASS"
        and run["stage"] == "seal"
        and run["source_pin"] == source_pin
        and run["result"] == file_row(root, root / "FIT_SEAL.json"),
        "successful actual seal stage receipt",
    )
    return models, seal
