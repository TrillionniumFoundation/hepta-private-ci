"""Seal completed evidence and derive summaries without fitting or model scoring."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import statistics
import struct
import tarfile
import zipfile

ROOT = Path("/home/qq/.local/share/hepta-research/hcsn-transport-ggn-481716a03823-v1")
STUDY = ROOT / "study-v1"
CONTROLLER = ROOT / "study-v1-controller"
PROTOCOL = "0b70d71f124ff31e37aaf3a41d5600ef0b2fb9efc57896479ec130cb3437b665"
COMPLETE = "24a8c466fd5df405a7a5727c04115199f735fda9f60baf1548231eed34f040b2"
EVALUATION = "5d4fa3efb566b654d6e500ce5a4d842e4e113a4da083dd65b9026bc3d148dfd8"
TIMING = "f05e30073b33f7e4473ddf2708bab756bc78915469ba84bce437c358159d081d"
LIMIT = 512000


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def encoded(value):
    return (
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


def save(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))


def package(path, members, manifest):
    meta = dict(manifest)
    meta["members"] = {
        name: {"bytes": len(value), "sha256": sha_bytes(value)}
        for name, value in members.items()
    }
    with zipfile.ZipFile(
        path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for name, value in sorted(members.items()):
            archive.writestr(name, value)
        archive.writestr("PACKAGE_MANIFEST.json", encoded(meta))
    if path.stat().st_size >= LIMIT:
        raise ValueError(("original blob limit", path.name, path.stat().st_size))
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha(path),
        "member_count": len(members),
        "manifest_sha256": sha_bytes(encoded(meta)),
    }


def npy_header(value):
    if value[:6] != b"\x93NUMPY":
        raise ValueError("not an original NPY member")
    version = tuple(value[6:8])
    if version == (1, 0):
        size, offset = struct.unpack("<H", value[8:10])[0], 10
    elif version in ((2, 0), (3, 0)):
        size, offset = struct.unpack("<I", value[8:12])[0], 12
    else:
        raise ValueError(("NPY version", version))
    if size > 65536:
        raise ValueError("unexpected unbounded NPY header")
    info = ast.literal_eval(value[offset : offset + size].decode("utf-8"))
    return {
        "version": list(version),
        "dtype": info["descr"],
        "shape": list(info["shape"]),
        "fortran_order": info["fortran_order"],
    }


def quality_delta(row):
    metrics, parent = row["metrics"], row["parent"]
    values = {
        "current_nll_gain": parent["current"]["nll"] - metrics["current"]["nll"],
        "protected_nll_increase": metrics["protected"]["nll"]
        - parent["protected"]["nll"],
        "protected_top1_loss": parent["protected"]["top1"]
        - metrics["protected"]["top1"],
    }
    failures = []
    if values["current_nll_gain"] < 0.10:
        failures.append("current_nll_gain_below_0.10")
    if values["protected_nll_increase"] > 0.10:
        failures.append("protected_nll_increase_above_0.10")
    if values["protected_top1_loss"] > 0.02:
        failures.append("protected_top1_loss_above_0.02")
    if "past" in metrics:
        values["past_nll_gain"] = parent["past"]["nll"] - metrics["past"]["nll"]
        if values["past_nll_gain"] < 0.05:
            failures.append("past_nll_gain_below_0.05")
    return {"values": values, "failed_conditions": failures}


def analyze(evaluation, timing):
    output = {
        "scope": "read-only reduction of original records; no new objective, gradient, prediction or training evaluation",
        "protocol_sha256": PROTOCOL,
        "failures": {},
        "transport_stages": {},
        "canonical_diagnostics": {},
        "quality_summary": evaluation["summary"],
        "clock_summary": timing["summary"],
        "clock_rows": [],
    }
    for key, row in evaluation["rows"].items():
        if not row["both_pass"]:
            arm, seed, stage = key.split("/")
            fit = read(STUDY / "prepared" / f"{arm}-{seed}" / "FIT.json")
            trace = fit["traces"][int(stage)]
            output["failures"][key] = {
                "dev": quality_delta(trace),
                "held": quality_delta(row),
                "dev_record": trace,
                "held_record": row,
            }
    all_outer, all_trials, all_pcg = [], [], []
    for seed in (137, 311, 557):
        fit = read(STUDY / "prepared" / f"transport_ggn64-{seed}" / "FIT.json")
        for trace in fit["traces"]:
            records = trace["solver"]["outer"]
            trials = [trial for row in records for trial in row["trials"]]
            pcgs = [row["pcg"] for row in records if "pcg" in row]
            all_outer.extend(records)
            all_trials.extend(trials)
            all_pcg.extend(pcgs)
            output["transport_stages"][f"{seed}/{trace['stage']}"] = {
                "dev_pass": trace["dev_gate"],
                "dev": quality_delta(trace),
                "accepted_outer_steps": trace["solver"]["accepted_steps"],
                "outer_status": [row["status"] for row in records],
                "gradient_norms_at_outer_start": [
                    row.get("gradient_norm") for row in records
                ],
                "objective_before": [row.get("objective_before") for row in records],
                "objective_after": [row.get("objective_after") for row in records],
                "accepted_alpha": [row.get("accepted_alpha") for row in records],
                "pcg_status": [row["status"] for row in pcgs],
                "pcg_relative_residual": [row["relative_residual"] for row in pcgs],
                "pcg_iterations": [row["iterations"] for row in pcgs],
                "psd_negative_eigenvalue_counts": [
                    r["projection"]["negative_eigenvalues"]
                    for r in trials
                    if "projection" in r
                ],
                "minimum_candidate_psd_eigenvalue": min(
                    r["projection"]["minimum_eigen_after"]
                    for r in trials
                    if "projection" in r
                ),
                "score_and_linear_operator_calls": trace["solver"]["calls"],
                "does_not_contain_gradient_at_final_accepted_point": True,
            }

    def count_status(rows):
        return {
            status: sum(row["status"] == status for row in rows)
            for status in sorted({row["status"] for row in rows})
        }

    output["solver_summary"] = {
        "outer_status_counts": count_status(all_outer),
        "trial_status_counts": count_status(all_trials),
        "pcg_status_counts": count_status(all_pcg),
        "maximum_pcg_relative_residual": max(r["relative_residual"] for r in all_pcg),
        "total_pcg_iterations": sum(r["iterations"] for r in all_pcg),
        "psd_projection_candidates_with_clipping": sum(
            r["projection"]["negative_eigenvalues"] > 0
            for r in all_trials
            if "projection" in r
        ),
        "minimum_candidate_psd_eigenvalue": min(
            r["projection"]["minimum_eigen_after"]
            for r in all_trials
            if "projection" in r
        ),
        "solver_final_stationarity_established": False,
        "scientific_quality_failure_is_not_overridden_by_passed_numerical_gates": True,
    }
    for seed in (137, 311, 557):
        for arm in ("task_bp32", "task_bp64"):
            fit = read(STUDY / "canonical" / f"canonical_{arm}-{seed}" / "FIT.json")
            original = read(STUDY / "prepared" / f"{arm}-{seed}" / "FIT.json")
            rows = []
            for stage, trace in enumerate(fit["traces"]):
                record = trace["canonical"]
                rows.append(
                    {
                        "stage": stage,
                        "canonical_record": record,
                        "original_penalty_numerator": record[
                            "original_penalty_numerator"
                        ],
                        "canonical_penalty_numerator": record[
                            "canonical_penalty_numerator"
                        ],
                        "deployed_dev_nll_delta": {
                            group: trace["metrics"][group]["nll"]
                            - original["traces"][stage]["metrics"][group]["nll"]
                            for group in trace["metrics"]
                        },
                        "deployed_held_nll_delta": {
                            group: evaluation["rows"][
                                f"canonical_{arm}/{seed}/{stage}"
                            ]["metrics"][group]["nll"]
                            - evaluation["rows"][f"{arm}/{seed}/{stage}"]["metrics"][
                                group
                            ]["nll"]
                            for group in trace["metrics"]
                        },
                    }
                )
            output["canonical_diagnostics"][f"{arm}/{seed}"] = {
                "geometry": fit["setup"]["geometry"],
                "stages": rows,
            }
    for record in timing["rows"]:
        result = record["result"]
        output["clock_rows"].append(
            {
                "arm": record["arm"],
                "seed": record["seed"],
                "returncode": record["returncode"],
                "wall_seconds": record["launch_to_exit_seconds"],
                "prefit_seconds": result["prefit_seconds"],
                "setup_seconds": result["setup"]["writer_setup_s"],
                "fit_seconds": result["fit_seconds"],
                "unused_cov_basis_seconds": result["setup"][
                    "original_unused_cov_basis_seconds"
                ],
                "dev_seconds": result["development_seconds"],
                "held_seconds": result["held_extract_and_six_stage_score_seconds"],
                "serialize_seconds": result["weight_serialization_and_hash_seconds"],
                "inside_process_cpu_seconds": result[
                    "inside_child_process_cpu_seconds"
                ],
                "cpu_interval_scope": result["cpu_interval_scope"],
                "max_rss_kib": result["maximum_resident_set_kib_linux"],
                "raw_parity_max_abs": result["raw_max_abs_vs_prepared"],
                "deployed_parity_max_abs": result["deployed_max_abs_vs_prepared"],
                "transport_parity_max_abs": result["state_max_abs_vs_prepared"],
                "held_metric_parity_max_abs": result[
                    "held_metrics_max_abs_vs_prepared_evaluation"
                ],
                "quality_parity_verified": result["quality_parity_verified"],
                "actual_adam_updates": result["actual_adam_updates"],
            }
        )
    output["cov_basis_medians_seconds"] = {
        arm: statistics.median(
            x["unused_cov_basis_seconds"]
            for x in output["clock_rows"]
            if x["arm"] == arm
        )
        for arm in ("task_bp32", "task_bp64")
    }
    return output


def main():
    for path, identity in (
        (ROOT / "STUDY_PROTOCOL_V2.json", PROTOCOL),
        (CONTROLLER / "COMPLETE.json", COMPLETE),
        (STUDY / "evaluation/RESULTS.json", EVALUATION),
        (STUDY / "timing/RESULTS.json", TIMING),
    ):
        if sha(path) != identity:
            raise ValueError(("completed original identity", str(path)))
    evaluation, timing = (
        read(STUDY / "evaluation/RESULTS.json"),
        read(STUDY / "timing/RESULTS.json"),
    )
    if len(timing["rows"]) != 9 or any(
        r["returncode"] != 0 or r["timed_out"] for r in timing["rows"]
    ):
        raise ValueError("completed fresh clocks")
    sealed = ROOT / "sealed-v1"
    sealed.mkdir(mode=0o700, exist_ok=False)
    packages = sealed / "packages"
    packages.mkdir()
    raw_files = []
    for folder in (STUDY, CONTROLLER, ROOT / "gates-attempt1"):
        for path in sorted(folder.rglob("*")):
            if path.is_symlink():
                raise ValueError(("symlink not admitted", str(path)))
            if path.is_file():
                raw_files.append(path)
    source_names = (
        "transport_study.py",
        "run_transport_protocol.py",
        "transport_solver.py",
        "frozen_retention_followup.py",
        "ORIGINAL_BETA_PROTOCOL.json",
        "NUMERICAL_RESULT_V1.json",
        "NUMERICAL_PROCESS_V1.json",
        "STUDY_PROTOCOL_V2.json",
        "transport_numerical_gate.py",
        "NUMERICAL_PROTOCOL_V1.json",
        "CONTROLLER_GROUP_GUARD.patch",
        "run_gate_v1.py",
        "GATES_PROCESS_V1.json",
        "GATES_PROCESS_V1.stdout",
        "GATES_PROCESS_V1.stderr",
        "seal_transport_results.py",
    )
    raw_files.extend(ROOT / name for name in source_names)
    original_manifest = {
        str(p.relative_to(ROOT)): {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in raw_files
    }
    save(
        sealed / "RAW_MANIFEST.json",
        {
            "schema": "hepta.transport-complete-raw-evidence.v1",
            "files": original_manifest,
        },
    )
    analysis = analyze(evaluation, timing)
    save(sealed / "ANALYSIS.json", analysis)
    raw_archive = ROOT / "transport-complete-raw-v1.tar.gz"
    with tarfile.open(raw_archive, "x:gz", compresslevel=6) as archive:
        for path in sorted(raw_files):
            archive.add(path, arcname=str(path.relative_to(ROOT)), recursive=False)
        archive.add(
            sealed / "RAW_MANIFEST.json", arcname="RAW_MANIFEST.json", recursive=False
        )
    for path in raw_files:
        if sha(path) != original_manifest[str(path.relative_to(ROOT))]["sha256"]:
            raise ValueError(("source changed during sealing", str(path)))
    metadata_groups = {
        name: {}
        for name in (
            "source",
            "controller",
            "prepared",
            "canonical",
            "timing",
            "evaluation",
        )
    }
    for path in raw_files:
        if path.suffix == ".npz":
            continue
        relative = str(path.relative_to(ROOT))
        if path.is_relative_to(STUDY):
            group = path.relative_to(STUDY).parts[0]
            if group not in metadata_groups:
                group = "source"
        elif path.is_relative_to(CONTROLLER):
            group = "controller"
        else:
            group = "source"
        metadata_groups[group][relative] = path.read_bytes()
    records = []
    for group, members in metadata_groups.items():
        records.append(
            package(
                packages / f"raw-{group}.zip",
                members,
                {
                    "kind": "complete original metadata",
                    "group": group,
                    "source_raw_archive": raw_archive.name,
                },
            )
        )
    records.append(
        package(
            packages / "raw-final-losses.zip",
            {
                "study-v1/evaluation/FINAL_LOSSES.npz": (
                    STUDY / "evaluation/FINAL_LOSSES.npz"
                ).read_bytes()
            },
            {"kind": "original per-example final losses"},
        )
    )
    weight_index, deduplicated = {}, {}
    byte_parity = {}
    for group in ("prepared", "canonical", "timing"):
        for folder in sorted((STUDY / group).iterdir()):
            if not folder.is_dir() or not (folder / "RAW.npz").is_file():
                continue
            sources = {
                name: folder / f"{name}.npz"
                for name in ("RAW", "HEADS", "STATE")
                if (folder / f"{name}.npz").is_file()
            }
            if group == "timing":
                original = STUDY / "prepared" / folder.name
                byte_parity[folder.name] = {
                    name: sha(path) == sha(original / path.name)
                    for name, path in sources.items()
                }
            for stage in range(6):
                key = f"{group}/{folder.name}/stage{stage}"
                members, source_members = {}, {}
                for name, path in sources.items():
                    with zipfile.ZipFile(path) as archive:
                        payload = archive.read(f"s{stage}.npy")
                    label = name + ".npy"
                    members[label] = payload
                    source_members[label] = {
                        "original_npz": str(path.relative_to(ROOT)),
                        "original_npz_sha256": sha(path),
                        "original_member": f"s{stage}.npy",
                        "payload_sha256": sha_bytes(payload),
                        **npy_header(payload),
                    }
                identity = tuple(
                    (name, sha_bytes(payload))
                    for name, payload in sorted(members.items())
                )
                if identity not in deduplicated:
                    filename = f"weights-{group}-{folder.name}-stage{stage}.zip"
                    record = package(
                        packages / filename,
                        members,
                        {
                            "kind": "complete original stage tensors",
                            "first_logical_key": key,
                            "original_members": source_members,
                        },
                    )
                    records.append(record)
                    deduplicated[identity] = record
                weight_index[key] = {
                    "package": deduplicated[identity]["file"],
                    "package_sha256": deduplicated[identity]["sha256"],
                    "original_members": source_members,
                }
    save(
        sealed / "WEIGHT_INDEX.json",
        {
            "schema": "hepta.transport-exact-weight-payload-index.v1",
            "weights": weight_index,
            "fresh_original_npz_byte_parity": byte_parity,
            "logical_stage_sets": len(weight_index),
            "unique_stage_packages": len(deduplicated),
        },
    )
    for name in ("RAW_MANIFEST.json", "ANALYSIS.json", "WEIGHT_INDEX.json"):
        records.append(
            package(
                packages / (name.removesuffix(".json").lower() + ".zip"),
                {name: (sealed / name).read_bytes()},
                {"kind": "complete read-only derived index"},
            )
        )
    save(
        sealed / "PACKAGES.json",
        {
            "schema": "hepta.transport-publication-packages.v1",
            "original_blob_limit": LIMIT,
            "limit_or_allowlist_changed": False,
            "packages": records,
            "package_count": len(records),
            "total_package_bytes": sum(r["bytes"] for r in records),
            "maximum_package_bytes": max(r["bytes"] for r in records),
            "raw_archive": {
                "path": str(raw_archive),
                "bytes": raw_archive.stat().st_size,
                "sha256": sha(raw_archive),
            },
            "raw_manifest_sha256": sha(sealed / "RAW_MANIFEST.json"),
            "analysis_sha256": sha(sealed / "ANALYSIS.json"),
            "weight_index_sha256": sha(sealed / "WEIGHT_INDEX.json"),
            "training_executed_by_packager": False,
        },
    )
    print(
        json.dumps(
            {
                "sealed": str(sealed),
                "packages": len(records),
                "package_bytes": sum(r["bytes"] for r in records),
                "raw_files": len(raw_files),
                "unique_stage_payloads": len(deduplicated),
                "packages_sha256": sha(sealed / "PACKAGES.json"),
                "analysis_sha256": sha(sealed / "ANALYSIS.json"),
                "raw_archive_bytes": raw_archive.stat().st_size,
                "raw_archive_sha256": sha(raw_archive),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
