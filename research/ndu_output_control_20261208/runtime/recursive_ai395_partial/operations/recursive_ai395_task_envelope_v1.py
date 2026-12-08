"""One original two-step task: bounded child, complete native retention, no retry."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import time
import traceback


ROOT = Path("/home/qq/HeptaRuntimeTasks/ndu-recursive-harmonic-two-step-20261208-88bf4ebef313")
RUNNER_SHA = "5609d10609533708949618649997de6fc30ae5bc47cee86ed12c9eb136837357"
PROTOCOL_SHA = "ed1d7397af34013ffeca208f7d15ae418f358d6f9fabb4018e66c3b6f783a4e0"
LABELS = ("components", "hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
METADATA_EXPORT_RESERVE = 1048576


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def size_tree(root):
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file())


def resources(limits):
    row = next(row for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::"))
    relative = PurePosixPath(row.split("::", 1)[1])
    require(".." not in relative.parts, "Escaping cgroup path")
    group = Path("/sys/fs/cgroup") / str(relative).lstrip("/")
    quota, period = (group / "cpu.max").read_text().split()
    memory = (group / "memory.max").read_text().strip()
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    require(quota != "max" and 0 < int(quota) * 100 <= int(period) * limits["cpu_quota_percent"],
            "Original host job did not enforce CPUQuota")
    require(memory != "max" and 0 < int(memory) <= limits["memory_max_bytes"],
            "Original host job did not enforce MemoryMax")
    require(nice >= limits["nice"], "Original host job did not enforce nice limit")
    return {"cpu_quota": int(quota), "cpu_period": int(period), "memory_max_bytes": int(memory),
            "nice": nice, "cgroup_path": str(group), "enforced_before_science": True}


class BoundedArchive:
    def __init__(self, stream, maximum, deadline):
        self.stream, self.maximum, self.deadline, self.count = stream, maximum, deadline, 0

    def write(self, data):
        require(time.monotonic() < self.deadline, "Retention wall budget exhausted; partial archive retained")
        require(self.count + len(data) <= self.maximum, "Compressed export total limit reached; partial archive retained")
        count = self.stream.write(data)
        self.count += count
        return count

    def tell(self):
        return self.count

    def flush(self):
        return self.stream.flush()


def retain(tree, label, destination, maximum, deadline, task_pin, runner, protocol, protocol_pin):
    task = runner.verify_task(tree, task_pin, protocol, protocol_pin, "ai395")
    files = {path.relative_to(tree).as_posix(): {"sha256": sha(path), "bytes": path.stat().st_size}
             for path in sorted(tree.rglob("*")) if path.is_file()}
    archive_path = destination / (label + ".tar.gz")
    with archive_path.open("xb") as stream:
        bounded = BoundedArchive(stream, maximum, deadline)
        with tarfile.open(fileobj=bounded, mode="w:gz", compresslevel=6) as archive:
            for name in files:
                archive.add(tree / name, arcname=label + "/" + name, recursive=False)
        stream.flush()
        os.fsync(stream.fileno())
    require(archive_path.stat().st_size <= maximum, "Complete compressed limit exceeded")
    seen = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive.getmembers():
            require(time.monotonic() < deadline, "Complete archive verification exceeded retention wall budget")
            relative = PurePosixPath(member.name)
            require(member.isfile() and not relative.is_absolute() and ".." not in relative.parts
                    and relative.parts[0] == label, "Nonregular or escaping produced archive member")
            name = PurePosixPath(*relative.parts[1:]).as_posix()
            require(name in files and name not in seen and member.size == files[name]["bytes"],
                    "Produced archive set or size differs")
            seen.add(name)
            with archive.extractfile(member) as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest() == files[name]["sha256"],
                        "Produced archive bytes differ from original scientific file")
    require(seen == set(files), "Produced archive omitted original scientific files")
    runner.verify_task(tree, task_pin, protocol, protocol_pin, "ai395")
    return {"archive": str(archive_path), "archive_sha256": sha(archive_path),
            "archive_bytes": archive_path.stat().st_size, "regular_files": len(files),
            "regular_bytes": sum(row["bytes"] for row in files.values()),
            "all_tree_and_archive_bytes_sizes_exact_sets_verified": True,
            "task_sha256": task_pin, "all_files_sha256": task["all_files_sha256"], "counts": task["counts"]}


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", choices=LABELS, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--execution-key", required=True)
    args = parser.parse_args()
    require(args.protocol_sha256 == PROTOCOL_SHA, "Different final preregistration")
    require(sys.flags.dont_write_bytecode, "The immutable source must run with -B")
    envelope = ROOT / "envelopes" / args.label
    envelope.mkdir(parents=True, exist_ok=False)
    write_json(envelope / "CLAIM.json", {"schema": "hepta.recursive-ai395.original-task-envelope.v1",
        "label": args.label, "execution_key": args.execution_key, "protocol_sha256": args.protocol_sha256,
        "automatic_retry": False, "scientific_population_may_be_replaced": False})
    child = None
    try:
        study = ROOT / "recursive-harmonic-two-step-v1"
        runner_path = study / "source/run_recursive_qualification_v1.py"
        require(sha(runner_path) == RUNNER_SHA, "Sealed scientific runner differs")
        spec = importlib.util.spec_from_file_location("sealed_recursive_runner", runner_path)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        protocol_path = study / "RECURSIVE_PROTOCOL_V1.json"
        protocol = runner.read_protocol(protocol_path, args.protocol_sha256)
        runner.verify_source(study / "source/RECURSIVE_SOURCE_MANIFEST_V1.json", protocol)
        archive_path = ROOT / "recursive_two_step_qualification_v1.tar.gz"
        require(sha(archive_path) == "92ae8a8166785363d35c929d0aafbb9c7db95623d266aca518e3b1b16805927b",
                "Final sealed source bundle differs")
        plan_path = study / "EXECUTION_PLAN.json"
        require(sha(plan_path) == "c26b63c628446e2cc8123556f4077cf9eb0f77ed0b4c6ebe7dd2d130d0d30d3a",
                "Published execution plan bytes differ")
        plan = json.loads(plan_path.read_bytes())
        require(plan["task_owned_root"] == str(ROOT) and plan["protocol_sha256"] == PROTOCOL_SHA
                and plan["source_manifest_sha256"] == protocol["source_manifest_sha256"]
                and plan["resource_limits"] == protocol["resource_limits"]
                and plan["selected_host"] == "ai395"
                and any(row["label"] == args.label and row["execution_key"] == args.execution_key for row in plan["tasks"]),
                "Changed original execution plan or key")
        limits = protocol["resource_limits"]
        require(limits["job_wall_seconds"] == 600 and limits["science_wall_seconds"] == 480
                and limits["retention_reserved_seconds"] == 120 and limits["compressed_limit_is_total_per_logical_task_not_per_part"]
                and limits["local_size_limit_is_total_per_logical_task"], "Preregistered operational contract differs")
        observation = resources(limits)
        free = shutil.disk_usage(ROOT).free
        require(free >= limits["dispatch_disk_free_min_bytes"], "Insufficient disk; no scientific dispatch")
        tree = ROOT / "tasks" / args.label
        require(not tree.exists(), "Original scientific output already exists; reconcile original key")
        argv = [sys.executable, "-B", str(runner_path), "--mode", "components" if args.label == "components" else "ancestor",
                "--runtime-profile", "ai395", "--protocol", str(protocol_path), "--protocol-sha256", args.protocol_sha256,
                "--source-manifest", str(study / "source/RECURSIVE_SOURCE_MANIFEST_V1.json"),
                "--base-archive", str(ROOT / "temporal_logmass_v2_candidate.tar.gz"),
                "--base-source-manifest", str(ROOT / "temporal-logmass-v2/source/TEMPORAL_SOURCE_MANIFEST_V2.json"),
                "--ancestor-manifest", str(study / "inputs/CHECKPOINTS.json"),
                "--execution-key", args.execution_key, "--output", str(tree)]
        if args.label != "components":
            argv += ["--ancestor", args.label, "--ancestor-root", str(ROOT / "original_ancestors")]
        deadline = started + limits["job_wall_seconds"] - 10
        science_budget = min(limits["science_wall_seconds"], deadline - time.monotonic() - limits["retention_reserved_seconds"])
        require(science_budget > 0, "No scientific budget remains before required retention reserve")
        request = {"argv": argv, "execution_key": args.execution_key, "resource_limits": limits,
                   "observed_resources": observation, "free_disk_before_dispatch": free,
                   "science_wait_budget_seconds": science_budget,
                   "same_original_native_process_group": True, "child_is_detached_session": False,
                   "protocol_sha256": args.protocol_sha256, "runner_sha256": RUNNER_SHA}
        write_json(envelope / "DISPATCH.json", request)
        scientific_started = time.monotonic()
        timed_out = False
        with (envelope / "SCIENCE_STDOUT.txt").open("xb") as stdout, (envelope / "SCIENCE_STDERR.txt").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                     start_new_session=False)
            try:
                returncode = child.wait(timeout=science_budget)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                returncode = child.wait(timeout=10)
        scientific_wall = time.monotonic() - scientific_started
        write_json(envelope / "SCIENCE_EXIT.json", {"returncode": returncode, "timed_out": timed_out,
                   "wall_seconds": scientific_wall, "allowed_wait_seconds": science_budget,
                   "stdout_sha256": sha(envelope / "SCIENCE_STDOUT.txt"),
                   "stderr_sha256": sha(envelope / "SCIENCE_STDERR.txt"),
                   "all_remaining_scientific_files_retained": True})
        require(returncode == 0 and not timed_out and scientific_wall <= limits["science_wall_seconds"],
                "Original scientific task failed or exceeded its wall bound; no retry or partial qualification")
        stdout_lines = (envelope / "SCIENCE_STDOUT.txt").read_text().splitlines()
        output = json.loads(stdout_lines[-1])
        require(output["status"] == "complete", "No complete original scientific receipt")
        raw_bytes = size_tree(tree)
        total_before_archive = raw_bytes + size_tree(envelope)
        max_archive = min(limits["compressed_export_max_bytes"] - METADATA_EXPORT_RESERVE,
                          limits["local_raw_archives_copies_max_bytes"] - total_before_archive
                          - METADATA_EXPORT_RESERVE - 65536)
        require(max_archive > 0, "Raw retained task exhausted total-copy budget; preserve original tree")
        destination = ROOT / "retention"
        destination.mkdir(exist_ok=True)
        retained = retain(tree, args.label, destination, max_archive, deadline,
                          output["task_sha256"], runner, protocol, args.protocol_sha256)
        elapsed = time.monotonic() - started
        total_bytes = size_tree(tree) + size_tree(envelope) + retained["archive_bytes"]
        require(total_bytes + 65536 <= limits["local_raw_archives_copies_max_bytes"]
                and elapsed < limits["job_wall_seconds"] and time.monotonic() < deadline,
                "Original task operational budget exceeded; scientific success is insufficient")
        require("torch" not in sys.modules, "Operational envelope imported Torch in parent")
        receipt = {"schema": "hepta.recursive-ai395.original-task-envelope.v1", "status": "retained_pending_external_export_admission",
                   "label": args.label, "execution_key": args.execution_key, "protocol_sha256": args.protocol_sha256,
                   "source_manifest_sha256": protocol["source_manifest_sha256"], "runtime_profile": "ai395",
                   "environment_sha256": protocol["runtime_profiles"]["ai395"]["environment_sha256"],
                   "native_cpu_memory_nice_enforced_before_scientific_dispatch": True, "resource_limits": limits,
                   "science_wall_timeout_actually_enforced": True,
                   "compressed_archive_limit_enforced_while_writing": True,
                   "raw_and_all_copy_limit_is_postexecution_admission_not_disk_quota": True,
                   "per_task_size_boundary": "scientific tree plus all task archives, parts, copies, envelope and original host receipts; read-only shared source and ancestor inputs excluded",
                   "observed_resources": observation, "science_wall_seconds": scientific_wall,
                   "envelope_wall_seconds_before_final_receipt": elapsed, "total_retained_bytes_before_final_receipt": total_bytes,
                   "scientific_tar_parts": 1, "extra_scientific_dispatches": 0,
                   "metadata_export_reserve_bytes": METADATA_EXPORT_RESERVE,
                   "metadata_reserve_is_not_measured_export_size": True,
                   "complete_export_manifest_and_original_host_receipts_admission_pending": True,
                   "parent_torch_imported": False, "original_host_job_receipt_required_for_final_collection": True,
                   **retained}
        write_json(envelope / "VERIFIED.json", receipt)
        print(json.dumps({"status": "retained_pending_external_export_admission", "label": args.label, "task_sha256": retained["task_sha256"],
                          "envelope_sha256": sha(envelope / "VERIFIED.json"), "counts": retained["counts"],
                          "archive_sha256": retained["archive_sha256"], "archive_bytes": retained["archive_bytes"]}))
    except BaseException as exc:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=10)
        write_json(envelope / "FAILED.json", {"schema": "hepta.recursive-ai395.original-task-envelope.v1",
                   "status": "failed", "label": args.label, "execution_key": args.execution_key,
                   "exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                   "all_remaining_original_files_and_partial_archives_retained": True,
                   "automatic_retry": False, "partial_success_admissible": False,
                   "wall_seconds": time.monotonic() - started})
        raise


if __name__ == "__main__":
    main()
