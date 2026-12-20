"""Verify one formally collected v5 fit shard; never fit or generate labels."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import stat
import sys
import tarfile
import time
import traceback


BASE_COMMIT = "423817d64e5f07251c0dc9d9bf4f0b75506e46af"
SOURCE_MANIFEST_SHA = "fdce1a21015579df60a5f06136682574f1b2efe58b5ceaec41416cc48705708e"
PROTOCOL_PATH = "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
PROTOCOL_SHA = "4a404c75cb668f6eb11cefef336c86469e3e692e30156237b5b6d45726153c3e"
DRIVER = "scripts/hepta_cells/joint_continual_sealed_v2.py"
MAX_ARCHIVE_BYTES = 128 * 1024**2
MAX_EXPANDED_BYTES = 2 * 1024**3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    require(
        not path.is_symlink() and path.is_file(), "regular file required: " + str(path)
    )
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def decode(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    def invalid(value):
        raise ValueError("nonfinite JSON constant: " + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read(path):
    require(not path.is_symlink() and path.is_file(), "regular JSON required")
    require(path.stat().st_size <= 64 * 1024**2, "JSON exceeds bounded input size")
    return decode(path.read_bytes())


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def canonical(name):
    path = PurePosixPath(name)
    require(
        bool(name)
        and "\\" not in name
        and not path.is_absolute()
        and ".." not in path.parts
        and str(path) == name,
        "noncanonical artifact member: " + name,
    )
    return path


def official_record(path, expected_sha, shard):
    raw = path.read_bytes()
    require(
        hashlib.sha256(raw).hexdigest() == expected_sha, "COLLECTED receipt SHA differs"
    )
    wrapper = decode(raw)
    require(wrapper.get("ok") is True, "official collect did not succeed")
    record = wrapper["result"]
    require(
        record["state"] == "COLLECTED"
        and record["provider"] == "colab"
        and record["outcome"]["compute_succeeded"] is True
        and record["outcome"]["provider_terminal_state"] == "succeeded"
        and record["effects"]["release"]["status"] == "confirmed"
        and not record["outputs"]["missing_expected_artifacts"],
        "formal successful collection and release required",
    )
    files = record["outputs"]["files"]
    require(
        len(files) == 2
        and {f["name"] for f in files} == {"evidence.tar.gz", "result.json"},
        "collected artifact set differs",
    )
    artifacts = {f["name"]: f for f in files}
    for name, row in artifacts.items():
        require(
            record["artifact_manifest"][name]
            == {"sha256": row["sha256"], "size": row["bytes"]},
            "official artifact identities differ",
        )
        path = Path(row["path"])
        require(
            path.is_absolute()
            and path.name == name
            and path.stat().st_size == row["bytes"]
            and sha(path) == row["sha256"],
            "collected original bytes differ",
        )
    result = read(Path(artifacts["result.json"]["path"]))
    require(
        result["schema"] == "hepta.seven-cell-audit-run.v5"
        and result["status"] == "COMPLETED"
        and result["stage"] == "FIT_ONLY"
        and result["job_shard"] == shard
        and result["confirmation_role_labels_generated"] is False
        and result["confirmation_outputs_observed"] is False,
        "provider result is not the fixed completed fit-only shard",
    )
    require(
        result["evidence_artifact"]
        == {
            "name": "evidence.tar.gz",
            "bytes": artifacts["evidence.tar.gz"]["bytes"],
            "sha256": artifacts["evidence.tar.gz"]["sha256"],
        },
        "result archive identity differs",
    )
    return record, artifacts, result


def extract_checked(archive_path, identity, destination):
    require(identity["bytes"] <= MAX_ARCHIVE_BYTES, "compressed artifact too large")
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    names, hashes, expanded = set(), {}, 0
    descriptor = os.open(archive_path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as original:
        before = os.fstat(original.fileno())
        require(
            stat.S_ISREG(before.st_mode) and before.st_size == identity["bytes"],
            "original archive is not pinned regular file",
        )
        require(
            hashlib.file_digest(original, "sha256").hexdigest() == identity["sha256"],
            "original archive SHA differs",
        )
        original.seek(0)
        with tarfile.open(fileobj=original, mode="r|gz") as archive:
            for member in archive:
                name = member.name.rstrip("/") if member.isdir() else member.name
                relative = canonical(name)
                require(
                    relative.parts[0] in ("source", "evidence") and name not in names,
                    "unexpected or duplicate archive path",
                )
                names.add(name)
                require(len(names) <= 10000, "archive has too many entries")
                target = destination.joinpath(*relative.parts)
                if member.isdir():
                    target.mkdir(mode=0o700, parents=True, exist_ok=True)
                    continue
                require(
                    member.isfile()
                    and member.sparse is None
                    and 0 <= member.size <= MAX_ARCHIVE_BYTES,
                    "nonregular/sparse/oversize archive member",
                )
                expanded += member.size
                require(
                    expanded <= MAX_EXPANDED_BYTES, "expanded artifact exceeds bound"
                )
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                digest, count = hashlib.sha256(), 0
                with archive.extractfile(member) as source, target.open("xb") as output:
                    while block := source.read(1024 * 1024):
                        output.write(block)
                        count += len(block)
                        digest.update(block)
                require(count == member.size, "short archive member")
                hashes[name] = digest.hexdigest()
        after = os.fstat(original.fileno())
        require(
            (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "original archive changed during extraction",
        )
        original.seek(0)
        require(
            hashlib.file_digest(original, "sha256").hexdigest() == identity["sha256"],
            "original archive bytes changed",
        )
    return hashes, expanded


def validate_manifests(root, expected, result, hashes=None):
    if hashes is None:
        hashes = {
            str(p.relative_to(root)): sha(p)
            for group in ("source", "evidence")
            for p in (root / group).rglob("*")
            if p.is_file()
        }
    require(
        hashes["source/SOURCE_MANIFEST.json"] == SOURCE_MANIFEST_SHA,
        "source image manifest bytes differ",
    )
    source = read(root / "source/SOURCE_MANIFEST.json")
    require(
        source == expected == result["source_manifest"]
        and source["base_commit"] == BASE_COMMIT
        and len(source["files"]) == 35
        and source["protocol_sha256"] == PROTOCOL_SHA,
        "source image differs from fixed dispatch",
    )
    wanted_source = {
        "source/" + name: digest for name, digest in source["files"].items()
    }
    require(
        {name for name in hashes if name.startswith("source/")}
        == set(wanted_source) | {"source/SOURCE_MANIFEST.json"},
        "source file set differs",
    )
    evidence = read(root / "evidence/MANIFEST.json")
    require(
        {name for name in hashes if name.startswith("evidence/")}
        == set(evidence) | {"evidence/MANIFEST.json"},
        "evidence file set differs",
    )
    for name, digest in (wanted_source | evidence).items():
        canonical(name)
        require(hashes.get(name) == digest, "declared artifact SHA differs: " + name)
    run = read(root / "evidence/run.json")
    require(
        all(result[key] == value for key, value in run.items()),
        "archive run receipt differs from final result",
    )
    require(
        not list(root.rglob("CONFIRMATION.json"))
        and not list(root.rglob("confirmation-*.npz"))
        and not list(root.rglob("postseal-panels")),
        "confirmation artifacts found in fit-only image",
    )
    return hashes, source, evidence


def check_models(root, shard, expected):
    source, directory = root / "source", root / "evidence" / f"fit-shard-{shard}"
    module_spec = importlib.util.spec_from_file_location(
        "v5_fixed_sealed_driver", source / DRIVER
    )
    driver = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(driver)
    manifest = driver.source_manifest(source)
    replay, core, study, protocol, protocol_sha = driver.prepare(source, manifest)
    require(driver.np.__version__ == "2.3.5", "cold NumPy version differs")
    metadata, seal = (
        read(directory / "PROTOCOL.json"),
        read(directory / "FIT_SHARD.json"),
    )
    seeds = list(range(2026121941 + 4 * shard, 2026121945 + 4 * shard))
    wanted = {(seed, rho) for seed in seeds for rho in (0, 1, 2)}
    require(
        metadata["schema"] == "hepta.joint-fit-shard.v2"
        and metadata["protocol"] == protocol
        and metadata["protocol_sha256"] == protocol_sha == PROTOCOL_SHA
        and metadata["source_sha256"] == manifest
        and metadata["driver_sha256"] == expected["files"][DRIVER]
        and metadata["shard_index"] == shard
        and metadata["partition"] == "confirmation"
        and metadata["smoke"] is False
        and metadata["seeds"] == seeds
        and metadata["correlation_indices"] == [0, 1, 2]
        and metadata["confirmation_generated"] is False
        and metadata["execution_workers"] == 2,
        "fit metadata/source contract differs",
    )
    require(
        seal["schema"] == "hepta.joint-fit-shard-seal.v2"
        and seal["status"] == "FITTED_WITHOUT_CONFIRMATION"
        and seal["shard_index"] == shard
        and seal["protocol_file_sha256"] == sha(directory / "PROTOCOL.json")
        and seal["confirmation_generated"] is False
        and not (directory / "FAILED.json").exists(),
        "fit shard seal differs",
    )
    require(
        len(seal["cases"]) == len(seal["fit_artifacts"]) == 12
        and {(c["seed"], c["rho"]) for c in seal["cases"]}
        == {(c["seed"], c["rho"]) for c in seal["fit_artifacts"]}
        == wanted,
        "full fixed 12-case set required",
    )
    require(
        {p.name for p in directory.iterdir() if p.is_dir()}
        == {f"{s}-{r}" for s, r in wanted},
        "case directories incomplete",
    )
    fits = {(r["seed"], r["rho"]): r["sha256"] for r in seal["fit_artifacts"]}
    cases = []
    for row in seal["cases"]:
        case_root = directory / f"{row['seed']}-{row['rho']}"
        fit_sha = fits[row["seed"], row["rho"]]
        driver.verify_case_files(replay, core, case_root, row, fit_sha, protocol)
        restored = driver.restore_case(core, study, case_root, row, fit_sha, protocol)
        trace = read(case_root / "TRAINING_TRACE.json")
        pre = core.restore(
            case_root / "warmup-model", trace["prewarmup_model"], protocol, row["seed"]
        )
        panels = replay.panels(core, case_root, protocol, "fit", None)
        cases.append(
            dict(
                seed=row["seed"],
                rho=row["rho"],
                model_pairs=len(restored["models"]),
                prewarmup_identities=pre["ids"],
                retained_fit_panels=len(panels),
                fit_evidence_sha256=fit_sha,
                trace_sha256=sha(case_root / "TRAINING_TRACE.json"),
            )
        )
    require(
        driver.source_manifest(source) == manifest, "source changed during cold restore"
    )
    return dict(
        fit_shard_sha256=sha(directory / "FIT_SHARD.json"),
        cases=cases,
        fit_process_python=metadata["python"],
        fit_process_numpy=metadata["numpy"],
        cold_numpy=driver.np.__version__,
        scientific_model_inference_performed=False,
        confirmation_labels_generated=False,
        training_performed=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collected", type=Path, required=True)
    parser.add_argument("--collected-sha256", required=True)
    parser.add_argument("--expected-source-manifest", type=Path, required=True)
    parser.add_argument("--shard", type=int, choices=(0, 1), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = dict(
        schema="hepta.v5-cold-fit-preparation.v1",
        status="FAILED",
        shard=args.shard,
        python=platform.python_version(),
        executable=sys.executable,
        pid=os.getpid(),
        script_sha256=sha(Path(__file__)),
        collected_sha256=args.collected_sha256,
        expected_source_manifest_sha256=SOURCE_MANIFEST_SHA,
        source_base_commit=BASE_COMMIT,
        training_performed=False,
        confirmation_labels_generated=False,
    )
    try:
        require(
            sha(args.expected_source_manifest) == SOURCE_MANIFEST_SHA,
            "expected source manifest differs",
        )
        expected = read(args.expected_source_manifest)
        record, artifacts, result = official_record(
            args.collected, args.collected_sha256, args.shard
        )
        image = args.output / "image"
        hashes, expanded = extract_checked(
            Path(artifacts["evidence.tar.gz"]["path"]),
            artifacts["evidence.tar.gz"],
            image,
        )
        hashes, source, evidence = validate_manifests(image, expected, result, hashes)
        report.update(
            archive=artifacts["evidence.tar.gz"],
            provider_result=artifacts["result.json"],
            provider_job_id=record["adapter_job_id"],
            provider_state=record["state"],
            release_status=record["effects"]["release"]["status"],
            source_files=len(source["files"]),
            evidence_files=len(evidence),
            artifact_files=len(hashes),
            expanded_bytes=expanded,
            evidence_manifest_sha256=hashes["evidence/MANIFEST.json"],
        )
        report.update(check_models(image, args.shard, expected))
        after, _, _ = validate_manifests(image, expected, result)
        require(after == hashes, "cold checks modified original extracted files")
        report["status"] = "VERIFIED_FIT_ONLY_NO_CONFIRMATION"
        report["all_extracted_input_sha256_unchanged"] = True
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started_wall
        report["process_cpu_seconds"] = time.process_time() - started_cpu
        write(args.output / "PREPARE_RECEIPT.json", report)
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
