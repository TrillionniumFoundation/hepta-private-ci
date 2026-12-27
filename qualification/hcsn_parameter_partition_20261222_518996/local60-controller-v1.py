"""One local ROG functional qualification; never a cloud execution."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import tarfile
import time
import traceback

ROOT = Path("/home/qian-qi/hepta-hcsn-partition-local60-20261221-518996-v1")
STAGED = Path("/home/qian-qi/hepta-hcsn-partition-20261221-518996-colab-v2-idfix")
SOURCE_SHA = "350bab82c434f6e9199844b35fe42035b891c20ecbbd7cbf75264debbdf5c915"
SOURCE_BYTES = 40660
INPUTS = {
 "hcsn-pen-phase-v1.bin": {"bytes": 10664, "sha256": "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"},
 "hcsn-pen-phase-v1-rows.bin": {"bytes": 500, "sha256": "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"},
}
PROFILE = {
 "scope": "local ROG functional qualification, not cloud or throughput evidence",
 "scientific_invocations": 1, "wall_seconds": 60,
 "rlimit_cpu_soft_seconds": 45, "rlimit_cpu_hard_seconds": 46,
 "rlimit_as_bytes": 1073741824, "rlimit_fsize_bytes": 4194304,
 "affinity_cpus": 1, "scientific_artifacts_total_max_bytes": 65536,
 "progress_max_bytes": 24576, "expected_named_cases": 241,
 "runtime_outer_timeout_seconds": 120, "runtime_outer_cpu_quota_percent": 100,
 "runtime_outer_memory_max_bytes": 1073741824,
 "deadline_scope": "parent monotonic wait and owned-child termination; no hard realtime guarantee",
 "runtime_cancellation_preserved": True, "cloud_auth_changed": False,
}
ARTIFACTS = ("hcsn_partition_outcome.json", "hcsn_partition_progress.jsonl", "hcsn_partition_execution.json")
os.umask(0o077)


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def regular_bytes(path, limit, exact_size=None, expected_sha=None):
    # Reject a pre-existing FIFO before open; not a concurrent path-replacement guarantee.
    require(stat.S_ISREG(os.lstat(path).st_mode), "pre-open regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid(), "owned single-link regular file: " + str(path))
        require(before.st_size <= limit, "bounded file size: " + str(path))
        if exact_size is not None:
            require(before.st_size == exact_size, "exact file size: " + str(path))
        chunks = []
        remaining = limit + 1
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        body = b"".join(chunks)
        after = os.fstat(fd)
        require(len(body) <= limit and after.st_size == len(body)
                and before.st_size == after.st_size, "bounded complete read: " + str(path))
        if exact_size is not None:
            require(len(body) == exact_size, "complete exact read: " + str(path))
        if expected_sha is not None:
            require(digest(body) == expected_sha, "file identity: " + str(path))
        return body
    finally:
        os.close(fd)


def create(path, body):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        require(stream.write(body) == len(body), "complete new file write")
        stream.flush()
        os.fsync(stream.fileno())
    require(regular_bytes(path, len(body), len(body), digest(body)) == body, "created file readback")


def save(name, value):
    body = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    create(ROOT / "evidence" / name, body)


def diagnostic(prefix, value):
    try:
        print(prefix + str(value), file=sys.stderr, flush=True)
    except BaseException:
        pass


def safe_save(name, value):
    try:
        save(name, value)
    except BaseException as error:
        diagnostic("LOCAL_EVIDENCE_WRITE_FAILED " + name + ": ", repr(error))


def main():
    require(sys.platform.startswith("linux"), "Linux resource controls required")
    require(not ROOT.exists(), "fresh local qualification root required")
    source = regular_bytes(STAGED / "entrypoint.py", SOURCE_BYTES, SOURCE_BYTES, SOURCE_SHA)
    inputs = {name: regular_bytes(STAGED / "inputs" / name, row["bytes"], row["bytes"], row["sha256"])
              for name, row in INPUTS.items()}
    allowed = sorted(os.sched_getaffinity(0))
    require(bool(allowed), "nonempty original CPU affinity")
    chosen_cpu = allowed[0]
    # AST inspection is metadata validation, not importing or executing science.
    expected_counts = None
    for node in ast.parse(source, filename="reviewed-entrypoint.py").body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "EXPECTED_CASE_COUNTS"
                                               for t in node.targets):
            expected_counts = ast.literal_eval(node.value)
    require(isinstance(expected_counts, dict) and sum(expected_counts.values()) == 241,
            "pinned source declares 241 cases")
    ROOT.mkdir(mode=0o700)
    for name in ("inputs", "outputs", "evidence"):
        (ROOT / name).mkdir(mode=0o700)
    create(ROOT / "entrypoint.py", source)
    create(ROOT / "controller.py", Path(__file__).read_bytes())
    for name, body in inputs.items():
        create(ROOT / "inputs" / name, body)

    child_source = """import hashlib,json,os,pathlib,resource,sys,time
root=pathlib.Path(sys.argv[1])
cpu=int(sys.argv[2])
os.umask(0o077)
os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_CPU,(45,46))
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
entry=root/'entrypoint.py'
body=entry.read_bytes()
if len(body)!=40660 or hashlib.sha256(body).hexdigest()!='350bab82c434f6e9199844b35fe42035b891c20ecbbd7cbf75264debbdf5c915':
    raise RuntimeError('child source identity mismatch')
profile={'scope':'local ROG, not cloud execution','pid':os.getpid(),'ppid':os.getppid(),
 'process_group':os.getpgrp(),'session_id':os.getsid(0),
 'observed_unix_ns':time.time_ns(),'observed_monotonic_ns':time.monotonic_ns(),
 'affinity':sorted(os.sched_getaffinity(0)),
 'rlimit_cpu':resource.getrlimit(resource.RLIMIT_CPU),
 'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),
 'rlimit_fsize':resource.getrlimit(resource.RLIMIT_FSIZE),
 'python_executable':sys.executable,'python_version':sys.version,'cwd':os.getcwd(),
 'source_bytes':len(body),'source_sha256':hashlib.sha256(body).hexdigest(),
 'exec_argv':[sys.executable,'-I','-B',str(entry)],
 'runtime_cancellation_process_group_preserved':True}
with (root/'evidence'/'child-profile.json').open('x') as stream:
    json.dump(profile,stream,sort_keys=True,indent=2)
    stream.write('\\n')
    stream.flush()
    os.fsync(stream.fileno())
os.execve(sys.executable,[sys.executable,'-I','-B',str(entry)],dict(os.environ))
"""
    create(ROOT / "child-launcher.py", child_source.encode())
    save("frozen-input-and-source-identities.json", {
      "schema": "hepta.hcsn-local60-frozen.v1", "profile": PROFILE,
      "scientific_entrypoint": {"bytes": SOURCE_BYTES, "sha256": SOURCE_SHA},
      "inputs": INPUTS, "expected_case_counts": expected_counts,
      "chosen_cpu_from_original_affinity": chosen_cpu, "original_affinity": allowed,
      "source_origin": str(STAGED), "fresh_root": str(ROOT),
      "preserved_colab_plan_failure": {"job_id": "1a29d1993de-d253-9393", "code": "NO_READY_ACCOUNT",
                                      "blocker": "AUTH_KEYRING_LOCKED"},
      "preserved_kaggle_readiness_failure": {"job_id": "1a29d2459db-d253-946e", "code": "HTTP_ERROR",
                                           "http_status": 401},
      "unchanged_source_header_mentions_cloud": True,
      "execution_authority": "separate root-authorized local qualification; no cloud admission claimed"})
    executable = Path(sys.executable).resolve(strict=True)
    save("controller-environment.json", {
      "python_executable": sys.executable, "resolved_executable": str(executable),
      "python_version": sys.version, "interpreter_sha256": digest(executable.read_bytes()),
      "controller_pid": os.getpid(), "process_group": os.getpgrp(), "session_id": os.getsid(0),
      "observed_unix_ns": time.time_ns(), "observed_monotonic_ns": time.monotonic_ns(),
      "cgroup": Path("/proc/self/cgroup").read_text(),
      "runtime_envelope": {"cpu_quota_percent": 100, "memory_max_bytes": 1073741824,
                           "timeout_seconds": 120},
      "own_source_sha256": digest(Path(__file__).read_bytes())})

    argv = [sys.executable, "-I", "-B", str(ROOT / "child-launcher.py"), str(ROOT), str(chosen_cpu)]
    child_env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                 "HEPTA_PRIVATE_INPUT_ROOT": str(ROOT / "inputs")}
    record = {"schema": "hepta.hcsn-local60-result.v1", "profile": PROFILE,
              "argv": argv, "cwd": str(ROOT / "outputs"), "environment": child_env,
              "scientific_invocations_attempted": 0, "timed_out": False,
              "scientific_returncode": None, "controller_exception": None,
              "evidence_validation_exception": None}
    process = None
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    begin_ns = time.monotonic_ns()
    deadline_ns = begin_ns + 60_000_000_000
    record.update(start_unix_ns=time.time_ns(), start_monotonic_ns=begin_ns,
                  original_deadline_monotonic_ns=deadline_ns)
    try:
        with (ROOT / "evidence" / "scientific.stdout.raw").open("xb") as out, \
             (ROOT / "evidence" / "scientific.stderr.raw").open("xb") as err:
            record["scientific_invocations_attempted"] = 1
            # Retain the runtime process group/session. No cancellation handler or new session.
            process = subprocess.Popen(argv, cwd=ROOT / "outputs", env=child_env,
                                       stdout=out, stderr=err, close_fds=True)
            record["scientific_pid"] = process.pid
            record["child_start_observed_unix_ns"] = time.time_ns()
            record["child_start_observed_monotonic_ns"] = time.monotonic_ns()
            save("original-scientific-invocation.json", record)
            try:
                process.wait(timeout=max(0.0, (deadline_ns - time.monotonic_ns()) / 1e9))
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            record["scientific_returncode"] = process.returncode
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    except BaseException:
        record["controller_exception"] = traceback.format_exc()
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            except BaseException as cleanup_error:
                diagnostic("OWNED_CHILD_CLEANUP_ERROR: ", repr(cleanup_error))
        if process is not None:
            record["scientific_returncode"] = process.returncode
        safe_save("original-controller-exception.json", record)
    record["end_unix_ns"] = time.time_ns()
    record["end_monotonic_ns"] = time.monotonic_ns()
    after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["child_resource_usage"] = {
        "user_cpu_seconds": after_usage.ru_utime - before_usage.ru_utime,
        "system_cpu_seconds": after_usage.ru_stime - before_usage.ru_stime,
        "max_rss_kib": after_usage.ru_maxrss,
        "scope": "single local child process; not throughput or cloud performance"}
    success = record["scientific_returncode"] == 0 and not record["timed_out"] and record["controller_exception"] is None
    record["scientific_success"] = success
    try:
        actual_profile = json.loads(regular_bytes(ROOT / "evidence" / "child-profile.json", 16384))
        require(actual_profile["pid"] == record["scientific_pid"], "child profile PID")
        require(actual_profile["affinity"] == [chosen_cpu], "one actual affinity CPU")
        require(actual_profile["rlimit_cpu"] == [45, 46], "actual CPU limits")
        require(actual_profile["rlimit_as"] == [1073741824, 1073741824], "actual AS limits")
        require(actual_profile["rlimit_fsize"] == [4194304, 4194304], "actual file limits")
        require(actual_profile["process_group"] == os.getpgrp()
                and actual_profile["session_id"] == os.getsid(0), "original cancellation group/session")
        regular_bytes(ROOT / "entrypoint.py", SOURCE_BYTES, SOURCE_BYTES, SOURCE_SHA)
        regular_bytes(STAGED / "entrypoint.py", SOURCE_BYTES, SOURCE_BYTES, SOURCE_SHA)
        for name, meta in INPUTS.items():
            for base in (ROOT / "inputs", STAGED / "inputs"):
                regular_bytes(base / name, meta["bytes"], meta["bytes"], meta["sha256"])
        record["actual_profile_and_input_pins_verified"] = True
        output_paths = list((ROOT / "outputs").iterdir())
        require(all(path.name in ARTIFACTS for path in output_paths), "only declared scientific artifacts")
        artifacts = {path.name: regular_bytes(path, 65536) for path in output_paths}
        require(sum(map(len, artifacts.values())) <= 65536, "actual combined scientific artifact budget")
        require(len(artifacts.get("hcsn_partition_progress.jsonl", b"")) <= 24576, "actual progress budget")
        record["scientific_artifacts"] = {name: {"bytes": len(body), "sha256": digest(body)}
                                          for name, body in artifacts.items()}
        if success:
            require(set(artifacts) == set(ARTIFACTS), "all three final scientific artifacts")
            outcome = json.loads(artifacts["hcsn_partition_outcome.json"])
            envelope = json.loads(artifacts["hcsn_partition_execution.json"])
            events = [json.loads(line) for line in artifacts["hcsn_partition_progress.jsonl"].splitlines()]
            require(outcome["status"] == "PASS_FIXED_FORMAT_AND_EXACT_PARTITION"
                    and envelope["status"] == "SUCCEEDED", "successful source result")
            partition = outcome["partition"]
            cases = partition["cases"]
            require(partition["cases_checked"] == 241 and len(cases) == 241
                    and len(set(map(tuple, cases))) == 241
                    and partition["counts"] == expected_counts, "complete unique named case result")
            announced = [[event["group"], event["name"]] for event in events if event["event"] == "case"]
            require(announced == cases, "complete raw case trace")
            require(events[0]["event"] == "started" and events[0]["process_id"] == record["scientific_pid"]
                    and events[-1]["event"] == "completed" and events[-1]["cases"] == 241,
                    "complete original invocation progress")
            for name, row in envelope["artifacts"].items():
                require(len(artifacts[name]) == row["bytes"] and digest(artifacts[name]) == row["sha256"],
                        "scientific artifact internal identity")
            record["validated_named_cases"] = 241
            record["validated_case_counts"] = expected_counts
            record["validated_scientific_status"] = outcome["status"]
    except BaseException:
        record["evidence_validation_exception"] = traceback.format_exc()
        diagnostic("LOCAL_EVIDENCE_VALIDATION_FAILED: ", record["evidence_validation_exception"])
    record["qualification_passed"] = success and record["evidence_validation_exception"] is None
    save("result.json", record)

    members = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_file():
            body = regular_bytes(path, 4194304)
            members.append({"path": str(path.relative_to(ROOT)), "bytes": len(body), "sha256": digest(body)})
    save("archive-index.json", {"schema": "hepta.hcsn-local60-archive.v1", "files": members,
                               "scope": "all original source, inputs, logs and artifacts; no scientific rerun"})
    archive = ROOT / "local60-complete-evidence-v1.tar.gz"
    with archive.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:gz") as pack:
            for row in members:
                pack.add(ROOT / row["path"], arcname=row["path"], recursive=False)
            pack.add(ROOT / "evidence" / "archive-index.json", arcname="evidence/archive-index.json", recursive=False)
        stream.flush()
        os.fsync(stream.fileno())
    archive_body = regular_bytes(archive, 16777216)
    receipt = {"root": str(ROOT), "qualification_passed": record["qualification_passed"],
               "scientific_returncode": record["scientific_returncode"], "timed_out": record["timed_out"],
               "scientific_invocations_attempted": record["scientific_invocations_attempted"],
               "validated_named_cases": record.get("validated_named_cases"),
               "archive": {"path": str(archive), "bytes": len(archive_body), "sha256": digest(archive_body)},
               "original_colab_failure_preserved": True, "original_kaggle_failure_preserved": True,
               "cloud_execution_claimed": False, "throughput_claimed": False}
    save("archive-receipt.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if record["qualification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
