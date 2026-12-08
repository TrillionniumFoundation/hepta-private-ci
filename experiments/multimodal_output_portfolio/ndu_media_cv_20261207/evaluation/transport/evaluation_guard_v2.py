"""Admit one immutable CV evaluation shard, then retain its complete output."""

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tarfile
import time
import traceback


ROOT = Path(
    "/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1"
)
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-closure-20261207-65a7539481f0/observer-native-v3-venv/bin/python"
SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
PROTOCOL = "5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4"
SELECTION_ASSIGNMENT = (
    "fbf5ae066486f84da14c8cf0c3ee0e6b83dc8f776c030b30e7443329a941d059"
)
MODULE = "experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_entry_v5"


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(Path(path).parent)


def pinned(path, expected):
    if sha(path) != expected:
        raise ValueError("Input byte identity differs: " + str(path))
    return json.loads(Path(path).read_bytes())


def validate_assignment(args):
    expected_name = (
        "FROZEN_EVALUATION_ASSIGNMENT.json"
        if args.role == "SELECTION"
        else "FROZEN_TEST_EVALUATION_ASSIGNMENT.json"
    )
    path = ROOT / expected_name
    assignment = pinned(path, args.assignment_sha256)
    if args.role == "SELECTION" and args.assignment_sha256 != SELECTION_ASSIGNMENT:
        raise ValueError("Original SELECTION assignment cannot be changed")
    if (
        args.role == "TEST"
        and assignment.get("prior_selection_assignment_sha256") != SELECTION_ASSIGNMENT
    ):
        raise ValueError("TEST is not bound to the original fresh SELECTION assignment")
    if any(
        assignment.get(key) != value
        for key, value in {
            "source_sha256": SOURCE,
            "registry_sha256": REGISTRY,
            "qualification_sha256": QUALIFICATION,
            "protocol_sha256": PROTOCOL,
            "expected_models": 44,
            "SELECTION_requests": 34496,
            "TEST_requests": 56320,
            "total_evaluation_requests": 90816,
        }.items()
    ):
        raise ValueError(
            "Evaluation assignment changed its population or scientific bindings"
        )
    width, count = (2156, 16) if args.role == "SELECTION" else (1760, 32)
    rows = assignment[args.role]
    if len(rows) != count or not 0 <= args.index < count:
        raise ValueError("Shard outside the frozen role population")
    for index, row in enumerate(rows):
        if (row["role"], row["index"], row["start"], row["stop"], row["requests"]) != (
            args.role,
            index,
            index * width,
            (index + 1) * width,
            width,
        ):
            raise ValueError(
                "Role ranges are not the original complete contiguous partition"
            )
    row = rows[args.index]
    if (
        row.get("disabled_until_selection_frozen") is True
        or row.get("case_population_sha256") is None
    ):
        raise ValueError("TEST assignment has not consumed the actual frozen selection")
    selected = assignment.get("selection_sha256")
    if args.role == "SELECTION":
        if selected is not None or row.get("selection_sha256") is not None:
            raise ValueError("SELECTION cannot consume a selection result")
    elif (
        type(selected) is not str
        or len(selected) != 64
        or row.get("selection_sha256") != selected
    ):
        raise ValueError("TEST requires one exact new selected-comparator identity")
    return assignment, row, selected


def preflight(assignment, row, role, selection_pin):
    cgroup = next(
        line.split(":", 2)[2]
        for line in Path("/proc/self/cgroup").read_text().splitlines()
        if line.startswith("0::")
    )
    root = Path("/sys/fs/cgroup") / cgroup.lstrip("/")
    cpu = (root / "cpu.max").read_text().split()
    memory = (root / "memory.max").read_text().strip()
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if (
        cpu[0] == "max"
        or int(cpu[0]) != int(cpu[1])
        or memory == "max"
        or int(memory) != 4294967296
        or nice < 10
    ):
        raise ValueError("Actual cgroup must admit one CPU, 4 GiB and nice at least 10")
    source_root = ROOT / "source"
    source = pinned(source_root / "SOURCE_MANIFEST.json", SOURCE)
    actual = {
        p.relative_to(source_root).as_posix()
        for p in source_root.rglob("*")
        if p.is_file()
    }
    if actual != set(source["files"]) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("Scientific source inventory differs")
    for name, expected in source["files"].items():
        if sha(source_root / name) != expected:
            raise ValueError("Scientific source file differs: " + name)
    qualification_path = ROOT / "qualification-cpu-v1/scientific_result/QUALIFIED.json"
    qualification = pinned(qualification_path, QUALIFICATION)
    verified = json.loads(
        (ROOT / "qualification-cpu-v1-independent-retention/VERIFIED.json").read_bytes()
    )
    if (
        verified.get("success") is not True
        or verified.get("qualification_sha256") != QUALIFICATION
        or verified.get("actual_requests") != 274
    ):
        raise ValueError("Complete independently retained qualification is missing")
    if (
        qualification.get("status") != "qualified"
        or qualification.get("runtime") != assignment["runtime"]
        or qualification.get("source_sha256") != SOURCE
    ):
        raise ValueError("Wrong source/runtime qualification")
    registry_path = ROOT / "models44-v1/MODEL_REGISTRY.json"
    registry = pinned(registry_path, REGISTRY)
    if (
        registry.get("source_sha256") != SOURCE
        or registry.get("protocol_sha256") != PROTOCOL
        or registry.get("qualification_sha256") != QUALIFICATION
        or registry.get("runtime") != assignment["runtime"]
        or registry.get("qualification") is not False
    ):
        raise ValueError("Wrong complete 44-model registry")
    keys = ("model_id", "ancestor", "arm", "replicate", "kind")
    if [
        {key: model[key] for key in keys} for model in registry["models"]
    ] != assignment["models"]:
        raise ValueError("Registry model population or order differs")
    for model in registry["models"]:
        packet = Path(model["packet"])
        if (
            packet.is_absolute()
            or ".." in packet.parts
            or sha(registry_path.parent / packet) != model["packet_sha256"]
        ):
            raise ValueError("Required immutable model packet differs")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source_root))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_plan_v5 import (
        evaluation_cases,
    )

    choices = None
    selection_path = ROOT / "SELECTION-analysis/SELECTION.json"
    if role == "TEST":
        selection = pinned(selection_path, selection_pin)
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_analysis_v5 import (
            validate_selection,
        )

        choices = validate_selection(
            selection, registry["models"], SOURCE, REGISTRY, qualification=False
        )
    cases = evaluation_cases(role, selection=choices)
    expected_count = 34496 if role == "SELECTION" else 56320
    if (
        len(cases) != expected_count
        or identity(cases) != assignment[role + "_population_sha256"]
        or identity(cases[row["start"] : row["stop"]]) != row["case_population_sha256"]
    ):
        raise ValueError("Actual declared case population or assigned slice differs")
    folder = ROOT / role / f"shard-{row['index']:02}"
    command = [
        PYTHON,
        "-B",
        "-m",
        MODULE,
        "evaluate",
        "--source-manifest",
        str(source_root / "SOURCE_MANIFEST.json"),
        "--source-sha256",
        SOURCE,
        "--registry",
        str(registry_path),
        "--registry-sha256",
        REGISTRY,
        "--qualification",
        str(qualification_path),
        "--qualification-sha256",
        QUALIFICATION,
        "--role",
        role,
        "--start",
        str(row["start"]),
        "--stop",
        str(row["stop"]),
        "--output",
        str(folder / "scientific_result"),
    ]
    if role == "TEST":
        command += [
            "--selection",
            str(selection_path),
            "--selection-sha256",
            selection_pin,
        ]
    if (
        row["cwd"] != str(source_root)
        or row["science_output"] != str(folder / "scientific_result")
        or row["argv"] != command
    ):
        raise ValueError(
            "Declared command differs from the reconstructed bounded command"
        )
    return command, {
        "cgroup": cgroup,
        "cpu_max": cpu,
        "memory_max": memory,
        "nice": nice,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("SELECTION", "TEST"), required=True)
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--assignment-sha256", required=True)
    args = parser.parse_args()
    assignment, row, selection_pin = validate_assignment(args)
    canonical = {
        "role": args.role,
        "index": args.index,
        "start": row["start"],
        "stop": row["stop"],
        "requests": row["requests"],
        "source_sha256": SOURCE,
        "protocol_sha256": PROTOCOL,
        "registry_sha256": REGISTRY,
        "qualification_sha256": QUALIFICATION,
        "assignment_sha256": args.assignment_sha256,
        "selection_sha256": selection_pin,
        "case_population_sha256": row["case_population_sha256"],
        "runtime": assignment["runtime"],
    }
    digest = identity(canonical)
    claims = ROOT / "EVALUATION_CLAIMS"
    claims.mkdir(exist_ok=True)
    sync_dir(ROOT)
    claim = claims / f"{args.role}-shard-{args.index:02}-{digest}"
    try:
        claim.mkdir()
    except FileExistsError:
        print(
            json.dumps(
                {
                    "status": "existing_immutable_claim",
                    "canonical_sha256": digest,
                    "scientific_completion_not_inferred": True,
                }
            ),
            flush=True,
        )
        return 75
    sync_dir(claims)
    write(
        claim / "CLAIM.json",
        {
            "canonical": canonical,
            "canonical_sha256": digest,
            "semantics": "at-most-once launch; a crash may consume a claim without launching; claims are never removed",
        },
    )
    parent = ROOT / args.role
    parent.mkdir(exist_ok=True)
    sync_dir(ROOT)
    folder = parent / f"shard-{args.index:02}"
    try:
        folder.mkdir()
    except FileExistsError:
        write(
            claim / "BLOCKED_OUTPUT.json",
            {
                "status": "existing_output_not_reused",
                "scientific_completion_not_inferred": True,
                "output": str(folder),
            },
        )
        return 75
    sync_dir(parent)
    started = time.perf_counter()
    report = {
        "schema": "hepta.media-cv-evaluation-envelope.v1",
        "canonical": canonical,
        "canonical_sha256": digest,
        "host": "rog",
        "platform": platform.platform(),
        "start_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "science_launched": False,
        "scientific_success": False,
    }
    child = None
    try:
        command, limits = preflight(assignment, row, args.role, selection_pin)
        report.update(command=command, actual_limits=limits)
        write(claim / "ADMISSION.json", report)
        env = dict(
            os.environ,
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUNBUFFERED="1",
            PYTHONPATH=str(ROOT / "source"),
        )
        with (
            (folder / "STDOUT.log").open("xb") as stdout,
            (folder / "STDERR.log").open("xb") as stderr,
        ):
            child = subprocess.Popen(
                command, cwd=ROOT / "source", env=env, stdout=stdout, stderr=stderr
            )
            report.update(science_launched=True, child_pid=child.pid)
            report["returncode"] = child.wait(timeout=900)
        result_path = folder / "scientific_result/RESULTS.json"
        if result_path.exists():
            result = json.loads(result_path.read_bytes())
            report.update(
                scientific_result_sha256=sha(result_path), scientific_result=result
            )
            binding = result["binding"]
            expected = {
                "source_sha256": SOURCE,
                "protocol_sha256": PROTOCOL,
                "registry_sha256": REGISTRY,
                "qualification_sha256": QUALIFICATION,
                "role": args.role,
                "qualification": False,
                "selection_sha256": selection_pin,
                "runtime": assignment["runtime"],
            }
            counts = all(
                result.get(key) == row["requests"]
                for key in (
                    "planned_requests",
                    "attempted_requests",
                    "returned_requests",
                    "sealed_rows",
                )
            )
            report["scientific_success"] = (
                report["returncode"] == 0
                and result.get("status") == "complete_assigned_shard"
                and all(binding.get(key) == value for key, value in expected.items())
                and counts
                and result.get("start") == row["start"]
                and result.get("stop") == row["stop"]
                and result.get("failure") is None
                and result.get("success_filter_used") is False
            )
            report["returned_episode_failures_retained"] = result.get(
                "returned_episode_failures"
            )
    except BaseException as error:
        report["failure"] = {
            "exception": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(
        stop_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        wall_seconds=time.perf_counter() - started,
        child_peak_rss_kib=usage.ru_maxrss,
        child_cpu_seconds=usage.ru_utime + usage.ru_stime,
    )
    write(folder / "ENVELOPE.json", report)
    receipt = {
        "schema": "hepta.media-cv-evaluation-retention.v1",
        "canonical_sha256": digest,
        "role": args.role,
        "index": args.index,
        "scientific_success": report["scientific_success"],
        "retention_success": False,
        "independent_archive_readback_pending": True,
    }
    try:
        files = []
        for path in sorted(folder.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unexpected output symlink")
            if path.is_file():
                files.append(
                    {
                        "path": path.relative_to(folder).as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": sha(path),
                    }
                )
        write(
            folder / "ALL_FILES.json",
            {"schema": "hepta.complete-retained-file-inventory.v1", "files": files},
        )
        archive = parent / f"shard-{args.index:02}.tar.gz"
        with tarfile.open(archive, "x:gz", compresslevel=1) as stream:
            stream.add(folder, arcname="shard")
            stream.add(claim, arcname="claim")
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        sync_dir(parent)
        receipt.update(
            archive=str(archive),
            archive_bytes=archive.stat().st_size,
            archive_sha256=sha(archive),
            inventoried_files=len(files),
            scientific_result_sha256=report.get("scientific_result_sha256"),
            source_sha256=SOURCE,
            qualification_sha256=QUALIFICATION,
            retention_success=True,
        )
    except BaseException as error:
        receipt["failure"] = {
            "exception": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
            "existing_partial_files_retained": True,
        }
    write(parent / f"shard-{args.index:02}.RETENTION.json", receipt)
    print(json.dumps(receipt, allow_nan=False), flush=True)
    return 0 if report["scientific_success"] and receipt["retention_success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
