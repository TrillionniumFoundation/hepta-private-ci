"""Two isolated children, fixed paired roster, and named-file evidence retention."""
import hashlib
import io
import json
import os
import pathlib
import signal
import stat
import subprocess
import sys
import tarfile
import time
import traceback

MANIFEST_SHA = "989ee64712568f96c5261d20689550476c70310a4df4b5a2893d9c752bc66e73"
TOTAL_NS = 180 * 10**9
WORK_NS = 150 * 10**9
SOURCE_PATHS = ("original/runtime_measure.py", "candidate/runtime_measure.py", "reference/bindings.py",
                "reference/runtime_owner.py", "qualification/retained_stat_fixture.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def put(path, raw):
    with path.open("xb") as stream:
        require(stream.write(raw) == len(raw), "complete create-only write")
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular_bytes(path, cap):
    require(path.is_absolute() and all(not item.is_symlink() for item in (path, *path.parents)), "no collection alias")
    initial = path.lstat()
    require(stat.S_ISREG(initial.st_mode) and initial.st_nlink == 1 and initial.st_size <= cap,
            "only bounded independently retained regular evidence")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular opened evidence")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(initial) == stamp(before) == stamp(after) and len(raw) == before.st_size <= cap,
            "unchanged complete evidence bytes")
    return raw


def child(root, label, command, deadline):
    began = time.monotonic_ns()
    begin = put(root / f"{label}_BEGIN.json", encoded({"argv": command, "cwd": str(root),
        "deadline_monotonic_ns": deadline, "parent_pid": os.getpid(), "began_ns": began, "automatic_retries": 0}))
    process = None
    error = None
    signals = []
    timed_out = False
    with (root / f"{label}_STDOUT.log").open("xb") as stdout, (root / f"{label}_STDERR.log").open("xb") as stderr:
        try:
            require(time.monotonic_ns() < deadline, "remaining original work budget before sole spawn")
            process = subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONHASHSEED": "0",
                     "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
                start_new_session=True)
            put(root / f"{label}_PID.json", encoded({"pid": process.pid, "begin": begin,
                                                   "observed_ns": time.monotonic_ns()}))
            try:
                process.wait(timeout=max(0, (deadline - time.monotonic_ns()) / 1e9))
            except subprocess.TimeoutExpired:
                timed_out = True
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    if process.poll() is not None:
                        break
                    os.killpg(process.pid, sig)
                    signals.append({"signal": int(sig), "at_ns": time.monotonic_ns()})
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
        except BaseException:
            error = traceback.format_exc()
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    signals.append({"signal": int(signal.SIGKILL), "at_ns": time.monotonic_ns()})
                    process.wait(timeout=2)
                except BaseException:
                    error += "\nORIGINAL_CHILD_TERMINATION_UNCERTAINTY\n" + traceback.format_exc()
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    exited = process is not None and process.poll() is not None
    observed = time.monotonic_ns()
    value = {"label": label, "begin": begin, "pid": None if process is None else process.pid,
             "original_child_exit_observed": exited, "returncode": None if process is None else process.poll(),
             "timed_out": timed_out, "signals": signals, "error": error,
             "observed_through_ns": observed, "deadline_monotonic_ns": deadline,
             "original_deadline_exceeded": observed >= deadline,
             "status": "UNKNOWN" if process is not None and not exited else
                       "FAILED" if error or timed_out or observed >= deadline or process is None
                                   or process.returncode != 0 else "RETURNED",
             "automatic_retries": 0}
    put(root / f"{label}_PROCESS_RESULT.json", encoded(value))
    return value


def allowed_evidence(root):
    names = ["TASK_BEGIN.json", "PLAN.json", "WORK_RESULT.json", "PORTABLE_SOURCE.py", "PAIR_CHILD.py"]
    names += ["BUNDLE/SOURCE_MANIFEST.json", *["BUNDLE/" + name for name in SOURCE_PATHS]]
    for label in ("FIXTURE", "PAIR"):
        names += [f"{label}_{suffix}" for suffix in ("BEGIN.json", "PID.json", "PROCESS_RESULT.json", "STDOUT.log", "STDERR.log")]
    names += ["fixture_out/" + name for name in ("BEGIN.json", "FIXTURE_NODES_BEFORE.json", "FIXTURE_NODES_AFTER.json",
                                                "DIFFERENTIAL_CASES.json", "RESULT.json", "FAILURE.json")]
    names += ["paired_out/" + name for name in ("BEGIN.json", "SOURCE_IDENTITIES.json", "SCAN_TRACE.jsonl",
                                               "FILE_PINS.jsonl", "CHECKPOINTS.json", "RESULT.json", "FAILURE.json")]
    names += [f"paired_out/replicate.{replicate}/data/leaf.{step:04d}.bin"
              for replicate in range(3) for step in range(1, 1025)]
    # Never enumerate or open fixture_out/fixtures; its FIFO and links stay on the host.
    return [(root / name, 32 if name.endswith(".bin") else 12 * 1048576) for name in names]


def archive_evidence(root, handle, deadline, require_complete):
    members, errors = [], []
    with tarfile.open(fileobj=handle, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for path, cap in allowed_evidence(root):
            if time.monotonic_ns() >= deadline - 3 * 10**9:
                errors.append({"path": str(path.relative_to(root)), "error": "original retention deadline reached"})
                break
            if not os.path.lexists(path):
                if require_complete and path.name != "FAILURE.json":
                    errors.append({"path": str(path.relative_to(root)), "error": "required original evidence missing"})
                continue
            try:
                raw = regular_bytes(path, cap)
                name = str(path.relative_to(root))
                if path.suffix == ".bin":
                    require(raw == int(path.name.split(".")[1]).to_bytes(8, "big") * 4,
                            "unchanged exact benchmark payload during archive")
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(raw), 0o600
                archive.addfile(info, io.BytesIO(raw))
                members.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            except BaseException:
                errors.append({"path": str(path.relative_to(root)), "error": traceback.format_exc()})
        index = {"schema": "hepta.retained-pair.evidence-index.v1", "members": members, "errors": errors,
                 "fixture_special_nodes_opened": False, "named_file_whitelist_only": True,
                 "archive_content_complete_for_available_whitelist": not errors}
        raw = encoded(index)
        put(root / "EVIDENCE_INDEX.json", raw)
        info = tarfile.TarInfo("EVIDENCE_INDEX.json")
        info.size, info.mode = len(raw), 0o600
        archive.addfile(info, io.BytesIO(raw))
    handle.flush()
    os.fsync(handle.fileno())
    return index


def run():
    began, cpu_began = time.monotonic_ns(), time.process_time_ns()
    work_deadline, deadline = began + WORK_NS, began + TOTAL_NS
    root = pathlib.Path.cwd()
    require(sys.platform == "linux", "Linux portable subprocess task")
    require(all(not os.path.lexists(root / name) for name in ("TASK_RESULT.json", "TASK_TERMINAL.json", "EVIDENCE.tar",
            "BUNDLE", "fixture_out", "paired_out")), "new task directory; never replace an old experiment")
    plan = {"schema": "hepta.retained-pair.plan.v1", "replicates": 3, "steps_per_replicate": 1024,
            "payload_bytes": 32, "paired_scans": 6144, "fixture_cases": 16,
            "order_rule": "original first iff (replicate + step - 1) is even",
            "task_limit_ns": TOTAL_NS, "work_limit_ns": WORK_NS, "cloud_timeout_seconds_required": 240,
            "source_manifest_sha256": MANIFEST_SHA, "prior_original_scan_seconds": 14.601588414,
            "prior_original_total_seconds": 20.751835921, "conservative_base_estimate_seconds": 106.060273005,
            "estimate_is_not_a_runtime_guarantee": True, "runtime_roster_changes": 0, "automatic_retries": 0}
    task_begin = put(root / "TASK_BEGIN.json", encoded({"plan": plan, "parent_pid": os.getpid(),
                                                       "started_monotonic_ns": began, "deadline_ns": deadline}))
    put(root / "TASK_RESULT.json", encoded({"schema": "hepta.retained-pair.task.v1", "status": "UNKNOWN_RUNNING",
        "task_begin": task_begin, "terminal": None, "unknown_cost_is_not_zero": True}))
    archive_handle = (root / "EVIDENCE.tar").open("xb")
    os.fsync(archive_handle.fileno())
    children, error, archive_error, evidence, index = [], None, None, None, None
    fixture_result = paired_result = None
    try:
        put(root / "PLAN.json", encoded(plan))
        portable = "PAYLOAD = " + repr(PAYLOAD) + "\nWRAPPER_BODY = " + repr(WRAPPER_BODY) + "\nexec(compile(WRAPPER_BODY, 'PORTABLE_WRAPPER_BODY.py', 'exec'))\n"
        put(root / "PORTABLE_SOURCE.py", portable.encode())
        payload = json.loads(PAYLOAD)
        manifest_raw = payload["manifest"].encode()
        require(hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA, "unchanged frozen source manifest")
        manifest = json.loads(manifest_raw)
        require(tuple(entry["path"] for entry in payload["files"]) == SOURCE_PATHS
                and [{key: entry[key] for key in ("bytes", "path", "sha256")} for entry in payload["files"]]
                    == manifest["files"], "exact frozen five-source closure")
        source_root = root / "BUNDLE"
        source_root.mkdir(mode=0o700)
        put(source_root / "SOURCE_MANIFEST.json", manifest_raw)
        for entry in payload["files"]:
            raw = entry["text"].encode()
            require(len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"], "exact frozen source bytes")
            path = source_root / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            put(path, raw)
        bench = payload["benchmark_child"].encode()
        require(hashlib.sha256(bench).hexdigest() == payload["benchmark_child_sha256"], "exact independent benchmark child")
        put(root / "PAIR_CHILD.py", bench)
        python = os.path.realpath(sys.executable)
        first = child(root, "FIXTURE", [python, "-I", "-S", "-B",
            str(source_root / "qualification/retained_stat_fixture.py"), "--output", str(root / "fixture_out"),
            "--manifest-sha256", MANIFEST_SHA], min(work_deadline, time.monotonic_ns() + 125 * 10**9))
        children.append(first)
        require(first["status"] == "RETURNED", "original adversarial child failed; no benchmark dispatch")
        fixture_result = json.loads(regular_bytes(root / "fixture_out/RESULT.json", 65536))
        require(fixture_result["status"] == "STABLE_TREE_EQUIVALENT_ONLY" and fixture_result["cases"] == 16
                and fixture_result["accepted"] == fixture_result["rejected"] == 8
                and fixture_result["source_manifest_sha256"] == MANIFEST_SHA, "entire fixed adversarial roster")
        second = child(root, "PAIR", [python, "-I", "-S", "-B", str(root / "PAIR_CHILD.py"),
            "--bundle", str(source_root), "--output", str(root / "paired_out"),
            "--deadline-monotonic-ns", str(work_deadline)], work_deadline)
        children.append(second)
        require(second["status"] == "RETURNED" and second["pid"] != first["pid"], "distinct original benchmark child returned")
        paired_result = json.loads(regular_bytes(root / "paired_out/RESULT.json", 262144))
        require(paired_result["status"] == "PAIRED_METADATA_MEASUREMENT_ONLY"
                and paired_result["completed_files"] == paired_result["completed_pairs"] == 3072
                and paired_result["completed_scans"] == 6144 and paired_result["process_pid"] == second["pid"]
                and paired_result["parent_pid"] == os.getpid() and paired_result["all_predeclared_pairs_equal"]
                and paired_result["source_manifest_sha256"] == MANIFEST_SHA
                and paired_result["scan_probes_or_monkeypatches"] is False,
                "complete unchanged paired roster in the actual child")
    except BaseException:
        error = traceback.format_exc()
    finally:
        try:
            put(root / "WORK_RESULT.json", encoded({"children": children, "error": error,
                "fixture_result": fixture_result, "paired_result": paired_result,
                "observed_wall_ns_before_archive": time.monotonic_ns() - began, "automatic_retries": 0}))
        except BaseException:
            archive_error = traceback.format_exc()
        try:
            index = archive_evidence(root, archive_handle, deadline,
                                     error is None and fixture_result is not None and paired_result is not None)
        except BaseException:
            archive_error = (archive_error or "") + "\nARCHIVE_FAILURE\n" + traceback.format_exc()
        finally:
            try:
                archive_handle.flush()
                os.fsync(archive_handle.fileno())
            except BaseException:
                archive_error = (archive_error or "") + "\nARCHIVE_FLUSH_FAILURE\n" + traceback.format_exc()
            finally:
                try:
                    archive_handle.close()
                except BaseException:
                    archive_error = (archive_error or "") + "\nARCHIVE_CLOSE_FAILURE\n" + traceback.format_exc()
        try:
            raw = regular_bytes(root / "EVIDENCE.tar", 32 * 1048576)
            evidence = {"path": "EVIDENCE.tar", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        except BaseException:
            archive_error = (archive_error or "") + "\nARCHIVE_PIN_FAILURE\n" + traceback.format_exc()
        ended, cpu_ended = time.monotonic_ns(), time.process_time_ns()
        status = "PASS" if error is None and archive_error is None and index is not None and not index["errors"] and ended < deadline else "FAILED"
        value = {"schema": "hepta.retained-pair.task.v1", "status": status, "task_begin": task_begin, "plan": plan,
                 "children": children, "error": error, "archive_error": archive_error, "evidence": evidence,
                 "fixture_result": fixture_result, "paired_result": paired_result,
                 "source_manifest_sha256": MANIFEST_SHA, "whole_task_observed_wall_ns": ended - began,
                 "parent_process_cpu_ns": cpu_ended - cpu_began, "whole_cgroup_cpu_ns": None,
                 "physical_write_bytes": None, "rss_bytes": None, "parent_never_runs_fixture_probes": True,
                 "reader_native_model_calls": 0, "formal_payload_reads": 0, "automatic_retries": 0,
                 "actual_runtime_owner_qualified": False, "formal_1200s_budget_qualification_established": False,
                 "fixture_special_nodes_recursively_opened": False, "failed_or_slow_samples_removed": False,
                 "provider_startup_final_write_and_exit_require_original_external_receipt": True}
        terminal_raw = encoded(value)
        publication_errors = []
        try:
            put(root / "TASK_TERMINAL.json", terminal_raw)
        except BaseException:
            publication_errors.append(traceback.format_exc())
        try:
            put(root / "TASK_RESULT_FINAL.tmp", terminal_raw)
            os.replace(root / "TASK_RESULT_FINAL.tmp", root / "TASK_RESULT.json")
        except BaseException:
            publication_errors.append(traceback.format_exc())
        print(json.dumps(value, sort_keys=True))
        if publication_errors:
            raise RuntimeError("terminal publication incomplete; retain every original control file: " + str(publication_errors))
    if value["status"] != "PASS":
        raise RuntimeError("original finite pair task failed; retain TASK_RESULT, TASK_TERMINAL and EVIDENCE")


run()
