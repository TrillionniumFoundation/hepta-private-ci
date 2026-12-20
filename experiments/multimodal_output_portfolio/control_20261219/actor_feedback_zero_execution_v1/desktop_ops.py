"""Fixed desktop staging and one supervised execution of the frozen zero-residual qualification."""

import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import platform
import resource
import stat
import subprocess
import sys
import time
import traceback
import zipfile


SCIENCE_GIT = "afa29d097b8f99f3885e65d8bb3ca75dd49a7ff9"
PLAN_SHA = "9e6890b911aadc5667c8e25d6502dff2ef1039cae1a390aeb01d8b3106173659"
TRANSFER_SHA = "e32e9783c01962aec6b191746426e841abdee30787b44965949e383c68473ad2"
TASKS = Path("/home/qian-qi/HeptaRuntimeTasks")
TASK = TASKS / "ndu-3179-actor-feedback-zero-20261219-v1"
SELF = TASKS / "ndu-3179-actor-feedback-zero-desktop-20261219-v1.py"
PLAN = TASKS / "ndu-3179-actor-feedback-zero-desktop-plan-20261219-v1.json"
ASSETS = TASKS / "ndu-3179-actor-budget-boundary-20261219-v1/assets"
SOURCE_NAMES = {"INPUT_CONTRACT.json", "SOURCE_INPUT_CONTRACT.json", "frozen_boundary_support.py",
                "feedback_actor.py", "tree_builder.py", "run_zero.py", "PROTOCOL_ZH.md", "SOURCE_REUSE.json"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path, pin=None, cap=4 << 20):
    path = Path(path)
    need(path.is_absolute() and path.is_relative_to(TASKS), "fixed operator task path")
    cursor = Path("/")
    for part in path.parts[1:]:
        need(part not in ("", ".", ".."), "canonical path component")
        cursor /= part
        need(not cursor.is_symlink(), "no source or output symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "bounded regular single-link file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    need(stamp(before) == stamp(after) == stamp(path.stat()) and len(raw) == before.st_size,
         "stable opened complete file")
    if pin is not None:
        need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "pinned original bytes")
    return raw


def write(path, raw):
    path = Path(path)
    need(path.is_relative_to(TASK) and not path.is_symlink(), "new task-local output")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": digest(raw)}


def runtime(plan):
    need(sys.platform == "linux" and platform.python_version() == "3.12.3", "original Linux Python")
    binary = Path(sys.executable).resolve(strict=True)
    need(str(binary) == plan["python"]["path"]
         and digest(read(binary, cap=16 << 20)) == plan["python"]["python_binary_sha256"],
         "original Python executable identity")
    scope = next(line.split("::", 1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    cg = Path("/sys/fs/cgroup") / scope.lstrip("/")
    memory, cpu = (cg / "memory.max").read_text().strip(), (cg / "cpu.max").read_text().split()
    need(memory == "2147483648" and len(cpu) == 2 and all(x.isdecimal() for x in cpu)
         and int(cpu[0]) == int(cpu[1]) > 0, "actual 2GiB and one-CPU cgroup")
    need(all(os.environ.get(key) == value for key, value in plan["thread_environment"].items()),
         "fixed native-thread environment")
    disk = os.statvfs(TASKS)
    available = disk.f_bavail * disk.f_frsize
    need(available >= 512 << 20, "bounded staging and output disk space available")
    return cg, {"python": platform.python_version(), "python_sha256": plan["python"]["python_binary_sha256"],
                "memory_max": int(memory), "cpu_max": cpu, "available_disk_bytes": available,
                "native_threads": len(list(Path("/proc/self/task").iterdir())),
                "thread_environment": plan["thread_environment"], "torch_not_imported_by_operator": True}


def validate_prepared(plan):
    observations = {"sources": {}, "assets": {}}
    for name, pin in plan["source_files"].items():
        raw = read(TASK / "science" / name, pin)
        observations["sources"][name] = {"bytes": len(raw), "sha256": digest(raw)}
    contract = parse(read(TASK / "science/SOURCE_INPUT_CONTRACT.json"))
    expected = {name: {key: row[key] for key in ("bytes", "sha256")}
                for name, row in contract["assets"].items()}
    need(expected == {name: {key: row[key] for key in ("bytes", "sha256")}
                      for name, row in plan["assets"].items()}, "same frozen 212 scientific assets")
    for name, pin in plan["assets"].items():
        raw = read(ASSETS / name, pin)
        observations["assets"][name] = {"bytes": len(raw), "sha256": digest(raw)}
    need(len(observations["sources"]) == 8 and len(observations["assets"]) == 212
         and sum(row["bytes"] for row in observations["assets"].values()) == 29678175,
         "complete fixed science source and input domain")
    return observations


def prepare(plan, source, plan_raw, report):
    TASK.mkdir(mode=0o700, parents=False, exist_ok=False)
    write(TASK / "operation.original.py", source)
    write(TASK / "deployment_plan.original.json", plan_raw)
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(raw) <= 1 << 20 and digest(raw) == TRANSFER_SHA, "exact bounded eight-source transfer")
    transfer = parse(raw)
    need(transfer["schema"] == "hepta.actor-feedback-zero.source-transfer.v1"
         and transfer["science_git"] == SCIENCE_GIT and set(transfer["files"]) == SOURCE_NAMES,
         "only frozen source transfer")
    for name, text in transfer["files"].items():
        body, pin = text.encode("utf-8"), plan["source_files"][name]
        need(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "transferred source identity")
        write(TASK / "science" / name, body)
    report.update(complete=True, scientific_process_started=False, scientific_code_executed=False,
                  source_transfer_sha256=TRANSFER_SHA, original_assets_directory=str(ASSETS),
                  original_assets_copied=False, observations=validate_prepared(plan),
                  input_postcheck_passed=True)


def output_files(plan):
    root, result, total = TASK / "run_01", {}, 0
    if not root.exists():
        return result
    need(root.is_dir() and not root.is_symlink(), "regular new scientific output directory")
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "no generated output symlinks")
        if path.is_dir():
            continue
        raw = read(path)
        total += len(raw)
        need(total <= plan["resources"]["maximum_science_output_bytes"], "scientific output byte cap")
        result[str(path.relative_to(root))] = {"bytes": len(raw), "sha256": digest(raw)}
        need(len(result) <= plan["resources"]["maximum_regular_output_files"], "scientific output file cap")
    return result


def terminate_child(child):
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)


def execute(plan, cg, report):
    prepared = parse(read(TASK / "PREPARE_RESULT.json"))
    need(prepared["complete"] is True and prepared["science_git"] == SCIENCE_GIT
         and prepared["plan_sha256"] == PLAN_SHA, "complete prior staging")
    need(not (TASK / "SCIENCE_DISPATCHED.json").exists() and not (TASK / "run_01").exists(),
         "exactly one scientific dispatch; existing attempts are never replayed")
    observations = validate_prepared(plan)
    write(TASK / "PRECHECK.json", canonical(observations))
    report["precheck_passed"] = True
    before_pids = set(map(int, (cg / "cgroup.procs").read_text().split()))
    boot = ("import runpy,sys; from pathlib import Path; p=Path(sys.argv[1]); "
            "sys.path.insert(0,str(p.parent)); sys.argv=sys.argv[1:]; runpy.run_path(str(p),run_name='__main__')")
    command = [plan["python"]["path"], "-I", "-B", "-c", boot, str(TASK / "science/run_zero.py"),
               "--assets", str(ASSETS), "--output", str(TASK / "run_01"),
               "--frozen-commit", SCIENCE_GIT]
    report["command"] = command
    write(TASK / "SCIENCE_DISPATCHED.json", canonical({"schema": "hepta.actor-feedback-zero.one-dispatch.v1",
        "dispatch_attempted": True, "child_start_not_proved_by_this_marker": True, "science_git": SCIENCE_GIT,
        "plan_sha256": PLAN_SHA, "idempotency_key": plan["idempotency_keys"]["science"]}))
    child = None
    try:
        with (TASK / "child.stdout.log").open("xb") as stdout, (TASK / "child.stderr.log").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=TASK / "science", stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, close_fds=True)
            report.update(scientific_process_started=True, child_pid=child.pid,
                          child_inherits_supervised_process_group=os.getpgid(child.pid) == os.getpgrp())
            need(report["child_inherits_supervised_process_group"], "child remains in runtime-supervised group")
            try:
                report["child_exit_code"] = child.wait(timeout=plan["resources"]["science_child_timeout_seconds"])
            except subprocess.TimeoutExpired:
                report["child_timeout"] = True
                terminate_child(child)
                report["child_exit_code"] = child.returncode
    finally:
        terminate_child(child)
        after_pids = set(map(int, (cg / "cgroup.procs").read_text().split()))
        report["new_cgroup_pids_after_child"] = sorted(after_pids - before_pids)
    need(not report["new_cgroup_pids_after_child"], "no new child processes remain in the bounded job")
    observed = output_files(plan)
    report["scientific_files"] = observed
    need(report.get("child_exit_code") == 0 and not report.get("child_timeout", False), "normal child exit zero")
    result = parse(read(TASK / "run_01/RESULT.json"))
    manifest = parse(read(TASK / "run_01/ARTIFACT_MANIFEST.json"))
    need(result["complete"] is True and result["exit_code"] == 0 and manifest["complete"] is True
         and result["decision"] == "ZERO_INIT_QUALIFIED"
         and result["forward_bit_equivalence_passed"] is True
         and result["original_32_floors_preserved"] is True
         and result["enabled_continuous_backward_passed"] is True
         and result["parameter_updates"] == result["optimizer_steps"] == result["candidate_proposals"] == 0,
         "complete original zero-residual qualification")
    expected = {name: {key: row[key] for key in ("bytes", "sha256")}
                for name, row in manifest["files"].items()}
    need(expected == {name: row for name, row in observed.items() if name != "ARTIFACT_MANIFEST.json"},
         "complete child manifest exactly covers generated originals")
    need(result["model_calls"] == {"initial": 16, "head": 1216, "root_policy": 16,
                                    "advance": 128, "successor_policy": 132}
         and result["fresh_work"]["actual_tree_count"] == 16
         and result["fresh_work"]["canonical_tree_payloads_saved"] == 1216
         and result["deployment_accepted"] is False and result["policy_improvement_claimed"] is False,
         "complete real-forward budget, no training or deployment claim")
    need(read(TASK / "run_01/qualified_zero_residual.f32le") == bytes(400), "actual zero component original")
    probes = parse(read(TASK / "run_01/gradient_probes.json"))
    need([row["node_index"] for row in probes["rows"]] == [1, 3, 5, 7]
         and probes["parameter_updates"] == probes["optimizer_steps"] == 0
         and probes["Hamilton_law_gradient_claimed"] is False,
         "four fixed continuous backward probes and no parameter update")
    need(validate_prepared(plan) == observations, "all source and input bytes stable after science")
    report.update(complete=True, decision=result["decision"], child_result=result,
                  source_and_input_postcheck_passed=True, scientific_manifest_verified=True)


def collect(plan):
    files = {"run_01/" + name: row for name, row in output_files(plan).items()}
    names = ("operation.original.py", "deployment_plan.original.json", "PREPARE_RESULT.json",
             "PRECHECK.json", "SCIENCE_DISPATCHED.json", "child.stdout.log", "child.stderr.log",
             "EXECUTION_RESULT.json")
    for name in names + tuple("science/" + name for name in sorted(SOURCE_NAMES)):
        path = TASK / name
        if path.exists():
            body = read(path)
            files[name] = {"bytes": len(body), "sha256": digest(body)}
    need(len(files) <= 300, "complete bounded original output set")
    cap = plan["resources"]["maximum_archive_bytes"]
    need(sum(row["bytes"] for row in files.values()) <= cap - (1 << 20), "archive member byte cap")
    zipped = TASK / "RESULTS.zip"
    with zipfile.ZipFile(zipped, "x", compression=zipfile.ZIP_STORED) as archive:
        for name, pin in sorted(files.items()):
            archive.writestr(name, read(TASK / name, pin))
            need(archive.fp.tell() <= cap, "bounded ZIP writing")
    raw_zip = read(zipped, cap=cap)
    packed = lzma.compress(raw_zip, format=lzma.FORMAT_XZ, preset=3)
    need(len(packed) <= cap, "bounded lossless archive")
    archive_pin = write(TASK / "RESULTS.zip.xz", packed)
    report = {"schema": "hepta.actor-feedback-zero.complete-original-collection.v1", "complete": True,
              "archive": {"name": "RESULTS.zip.xz", **archive_pin},
              "uncompressed_zip": {"bytes": len(raw_zip), "sha256": digest(raw_zip)},
              "files": files, "all_eight_science_sources_included": True,
              "original_212_input_assets_not_duplicated": True,
              "failed_or_partial_scientific_outputs_preserved_without_reclassification": True}
    write(TASK / "COLLECTION.json", canonical(report))
    return {"complete": True, "files": len(files), "archive": report["archive"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "science"))
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--operation-git", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    report = {"schema": "hepta.actor-feedback-zero.desktop-operation-result.v1", "mode": args.mode,
              "science_git": SCIENCE_GIT, "declared_operation_git": args.operation_git,
              "plan_sha256": PLAN_SHA, "source_sha256": args.source_sha256,
              "complete": False, "scientific_process_started": False,
              "per_file_identity_not_atomic_snapshot": True, "existing_inputs_modified": False}
    code, plan, admitted = 1, None, False
    try:
        need(Path(__file__).resolve() == SELF, "fixed operation source path")
        need(len(args.operation_git) == 40 and all(c in "0123456789abcdef" for c in args.operation_git),
             "declared frozen operator commit")
        source, plan_raw = read(SELF, cap=131072), read(PLAN, cap=131072)
        need(digest(source) == args.source_sha256 and digest(plan_raw) == PLAN_SHA,
             "actual frozen operator and deployment plan bytes")
        plan = parse(plan_raw)
        need(plan["schema"] == "hepta.actor-feedback-zero.desktop-operation.v1"
             and plan["science_git"] == SCIENCE_GIT and plan["host"] == "desktop"
             and plan["target_root"] == str(TASK) and plan["operation_source_path"] == str(SELF)
             and plan["plan_path"] == str(PLAN) and plan["original_assets_root"] == str(ASSETS)
             and set(plan["source_files"]) == SOURCE_NAMES,
             "closed operation target and eight-file source domain")
        admitted = True
        cg, report["runtime"] = runtime(plan)
        report["expected_idempotency_key"] = plan["idempotency_keys"][args.mode]
        if args.mode == "prepare":
            prepare(plan, source, plan_raw, report)
        else:
            execute(plan, cg, report)
        need(read(SELF) == source and read(PLAN) == plan_raw, "operator source and plan postcheck")
        code = 0
    except BaseException as error:
        report.update(complete=False, error={"type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(limit=12)})
    finally:
        report.update(exit_code_before_collection=code, wall_seconds=time.monotonic() - started,
                      cpu_seconds=time.process_time() - cpu_started,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      child_usage={"user_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                                   "system_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime})
        if admitted and TASK.is_dir():
            try:
                name = "PREPARE_RESULT.json" if args.mode == "prepare" else "EXECUTION_RESULT.json"
                write(TASK / name, canonical(report))
                if args.mode == "science":
                    report["collection"] = collect(plan)
            except BaseException as publication:
                code = 2
                report["publication_error"] = {"type": type(publication).__name__, "message": str(publication)}
        print(canonical({"complete": code == 0 and report["complete"], "mode": args.mode,
                         "exit_code": code, "scientific_process_started": report["scientific_process_started"],
                         "output_root": str(TASK), "error": report.get("error"),
                         "publication_error": report.get("publication_error"),
                         "collection": report.get("collection")}).decode(), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
