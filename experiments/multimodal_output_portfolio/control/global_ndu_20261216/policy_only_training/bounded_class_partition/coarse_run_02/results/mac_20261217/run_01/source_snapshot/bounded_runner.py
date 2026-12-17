"""One fixed heldout16 coarse enclosure process; retain raw and gzip bytes."""
import time
START = time.monotonic()
import argparse
import hashlib
import gzip
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import traceback
import types
import math

TASK = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-coarse-partition-20261217-v2")
PINS = {
    "strict_intervals.py": {
        "bytes": 12547,
        "sha256": "c946e41089631e26c7ed7943d651fcfd336ac129ace8822ca930b4b6da709f0d",
        "git_blob": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc"
    },
    "partition_rows.py": {
        "bytes": 10980,
        "sha256": "165c1509b25bb4fe740cb3920f6c5fa82e609f5e2f2cafe55cb6e28a32a67897",
        "git_blob": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8"
    },
    "bounded_policy_partition_plan.py": {
        "bytes": 8661,
        "sha256": "dad3f7f8e47b6fc068f70cf7c557aa8bc9177f02cfe4ee4c556c7b6b5adfacc1",
        "git_blob": "97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d"
    },
    "evaluate_bounded_partition.py": {
        "bytes": 14172,
        "sha256": "591b0fd0fe931ac3bbd424297ce1fee4dea8d814a8f67bf90f76a52ccc392e16",
        "git_blob": "6d45baf28faa556c60bdc0cc00a6ddf8f29735ad"
    }
}
WALL = 240.0
CLEANUP = 2.0
RSS_LIMIT = 512 * 1024**2
TOTAL_LIMIT = 16 * 1024**2
FINAL_LIMIT = 64 * 1024
PAYLOAD_LIMIT = TOTAL_LIMIT - 4 * 512 * 1024
LOG_LIMIT = 1024**2
CHUNK_LIMIT = 40 * 1024
CHILD_PAYLOAD_LIMIT = 9 * 1024**2
PROMPT_LIMIT = 512 * 1024
RESULT_LIMIT = 128 * 1024
MODULE_ORDER = ("strict_intervals", "bounded_policy_partition_plan", "partition_rows", "evaluate_bounded_partition")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, limit=1024**2):
    p = path.absolute()
    need(p == p.resolve(strict=True) and not p.is_symlink(), "canonical input")
    s = p.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= limit, "ordinary bounded input")
    raw = p.read_bytes()
    need(len(raw) == s.st_size, "input size changed")
    return raw


def write(path, raw):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def json_bytes(value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= FINAL_LIMIT, "final JSON reserve exceeded")
    return raw


def publish(path, value, failure_replace=False):
    raw = json_bytes(value)
    if not failure_replace:
        write(path, raw)
    else:
        need(value.get("passed") is False, "only failed receipt may replace")
        temp = path.with_name("receipt.failure.tmp")
        write(temp, raw)
        os.replace(str(temp), str(path))
    fd = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def observe(child):
    pid, status, usage = os.wait4(child.pid, os.WNOHANG)
    if not pid:
        return None
    child.returncode = os.waitstatus_to_exitcode(status)
    return usage


def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 181))
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current > 15:
        raise RuntimeError("cannot silently replace the fixed nice profile")
    os.nice(15 - current)


def inventory(root, staging_bytes):
    files, total = {}, 0
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "output symlink")
        if path.is_dir():
            continue
        raw = read(path, TOTAL_LIMIT)
        relative = path.relative_to(root).as_posix()
        total += len(raw)
        need(total + staging_bytes <= PAYLOAD_LIMIT, "task payload excludes reserved final JSON capacity")
        files[relative] = identity(raw)
    return {"schema": "hepta.bounded-partition.run-artifacts.v1", "files": files,
            "payload_bytes": total, "staging_bytes_excluded_from_file_inventory": staging_bytes,
            "final_json_cap_each": FINAL_LIMIT,
            "total_limit_bytes": TOTAL_LIMIT, "archive_download_not_performed": True}


def stage_identity(source, expected_manifest):
    manifest_path = TASK / "incoming" / "manifest.json"
    manifest_raw = read(manifest_path)
    need(identity(manifest_raw)["sha256"] == expected_manifest, "stage manifest identity")
    staged = json.loads(read(TASK / "source_stage_receipt.json"))
    need(staged["passed"] is True and staged["manifest_sha256"] == expected_manifest,
         "successful one-time source stage")
    expected_names = set(PINS) | {"bounded_runner.py", "PROTOCOL_ZH.md"}
    need({p.name for p in source.iterdir()} == expected_names, "fixed staged source closure")
    actual = {name: identity(read(source / name)) for name in sorted(expected_names)}
    need(actual == staged["staged_sources"], "staged bytes differ from stage receipt")
    return actual


def staging_inventory(out):
    values = {}
    for path in sorted(TASK.rglob("*")):
        if path == out or out in path.parents:
            continue
        need(not path.is_symlink(), "task staging symlink")
        if path.is_dir():
            continue
        values[path.relative_to(TASK).as_posix()] = identity(read(path))
    need(sum(v["bytes"] for v in values.values()) <= 1024**2, "retained staging cap")
    return values


def validate(result, calculation):
    need(result["arithmetic_complete"] is True, "incomplete arithmetic")
    need(result["verdict"] in ("strict_ideal_gain", "strict_ideal_loss_for_this_candidate", "inconclusive"),
         "unrecognized mathematical verdict")
    need(result["ideal_real_constants_only"] is True
         and result["F64_sampler_error_verified"] is False
         and result["original_training_trial_modified"] is False
         and result["statistical_acceptance"] is False
         and result["RNG_calls"] == 0 and result["actor_calls"] == 0
         and result["mesh_refinements"] == 0 and result["grid"] == "original_heldout16_only",
         "fixed ideal-model scope")
    work = result["work"]
    need(work["CDF_interval_calls"] == 12208 and work["physical_rows"] == 160
         and work["grouped_terms"] == 2064 and 0 <= work["Taylor_summed_terms"] <= 4712288,
         "fixed work closure")
    summaries = result["prompt_summaries"]
    coordinates = ("-7/8", "-3/8", "3/8", "7/8")
    expected_prompts = [[x, y] for x in coordinates for y in coordinates]
    need(len(summaries) == 16, "all original prompts required")
    for index, summary in enumerate(summaries):
        raw = read(calculation / ("prompt_%02d.json" % index), PROMPT_LIMIT)
        row = json.loads(raw)
        need(summary["index"] == index and summary["prompt"] == expected_prompts[index]
             and row["prompt"] == summary["prompt"] and len(raw) == summary["record_bytes"]
             and row["cdf_interval_calls"] == 763 and row["physical_rows"] == 10
             and len(row["count_flag_terms"]) == 129
             and row["retained_partition"] == summary["retained_partition"],
             "complete per-prompt record")
    return {"prompts": 16, "count_flag_terms": 2064, "physical_rows": 160,
            "CDF_interval_calls": 12208, "verdict": result["verdict"]}


def child_main(args):
    remaining = float(args.remaining_seconds)
    need(math.isfinite(remaining) and 0 < remaining <= WALL,
         "inherited finite remaining duration")
    deadline = START + remaining
    source, out = Path(args.source_dir).absolute(), Path(args.output).absolute()
    need(source == TASK / "run_01" / "source_snapshot"
         and out == TASK / "run_01" / "calculation", "fixed child namespace")
    out.mkdir(mode=0o700)
    own = read(Path(__file__))
    need(identity(own)["sha256"] == args.runner_sha256, "child runner source")
    need(sys.version_info[:3] == (3, 9, 6) and sys.platform == "darwin"
         and sys.flags.isolated == 1 and sys.flags.optimize == 0, "child interpreter")
    started = {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
               "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
               "nice": os.getpriority(os.PRIO_PROCESS, 0), "isolated": sys.flags.isolated,
               "optimize": sys.flags.optimize, "python": sys.version,
               "pid": os.getpid(), "remaining_phase_seconds": deadline - time.monotonic(),
               "inherited_remaining_seconds": remaining, "local_start_monotonic": START,
               "local_deadline_monotonic": deadline,
               "clock_scope": "child_process_local_rebase_parent_whole_phase_is_authority"}
    need(started["cpu"] == [180, 181] and started["core"] == [0, 0]
         and started["nice"] == 15, "child observed resources")
    publish(out / "started.json", started)
    record = {"schema": "hepta.bounded-partition.child.v1", "passed": False,
              "compiled_modules": [], "completed_prompts": [], "RNG_calls": 0, "actor_calls": 0,
              "inherited_remaining_seconds": remaining, "local_deadline_monotonic": deadline,
              "clock_scope": started["clock_scope"]}
    before = {}
    payload = (out / "started.json").stat().st_size
    try:
        modules = {}
        for name in MODULE_ORDER:
            need(time.monotonic() < deadline, "deadline before module")
            raw = read(source / (name + ".py"))
            need(identity(raw) == PINS[name + ".py"], "frozen module bytes")
            before[name + ".py"] = identity(raw)
            need(name not in sys.modules, "unexpected preloaded local module")
            module = types.ModuleType(name)
            module.__file__ = str(source / (name + ".py"))
            sys.modules[name] = module
            exec(compile(raw, module.__file__, "exec"), module.__dict__)
            modules[name] = module
            record["compiled_modules"].append(name)

        def emit(index, raw):
            nonlocal payload
            need(type(raw) is bytes and len(raw) <= PROMPT_LIMIT
                 and index == len(record["completed_prompts"]) and 0 <= index < 16,
                 "ordered bounded prompt output")
            need(time.monotonic() < deadline, "deadline before prompt publication")
            need(payload + len(raw) + RESULT_LIMIT + FINAL_LIMIT <= CHILD_PAYLOAD_LIMIT,
                 "original nine-MiB calculation payload")
            path = out / ("prompt_%02d.json" % index)
            write(path, raw)
            payload += len(raw)
            record["completed_prompts"].append({"index": index, **identity(raw)})
            print(json.dumps({"complete_prompt": index, "bytes": len(raw)}), flush=True)
            need(time.monotonic() < deadline, "deadline after prompt publication")

        result = modules["evaluate_bounded_partition"].evaluate_fixed_profile(emit, deadline)
        record["coverage"] = validate(result, out)
        raw = modules["evaluate_bounded_partition"].compact_json(result, RESULT_LIMIT)
        need(payload + len(raw) + FINAL_LIMIT <= CHILD_PAYLOAD_LIMIT, "final calculation payload")
        write(out / "result.json", raw)
        payload += len(raw)
        record["result_identity"] = identity(raw)
        record["passed"] = True
    except BaseException as error:
        record["error_type"], record["error"] = type(error).__name__, str(error)
        record["traceback"] = traceback.format_exc()
    finally:
        try:
            after = {name: identity(read(source / name)) for name in PINS}
            need(before == after == PINS and read(Path(__file__)) == own, "child sources changed")
            record["source_before"], record["source_after"] = before, after
        except BaseException as error:
            record["passed"] = False
            record["source_error"] = type(error).__name__ + ": " + str(error)
        record["payload_before_child_receipt"] = payload
        if time.monotonic() > deadline:
            record["passed"], record["late_publication"] = False, True
        publish(out / "child_receipt.json", record)
        if time.monotonic() > deadline and record["passed"]:
            record["passed"], record["late_publication"] = False, True
            publish(out / "child_receipt.json", record, failure_replace=True)
    print(json.dumps({"child_passed": record["passed"],
                      "completed_prompts": len(record["completed_prompts"])}), flush=True)
    if time.monotonic() > deadline and record["passed"]:
        record["passed"], record["late_after_stdout"] = False, True
        publish(out / "child_receipt.json", record, failure_replace=True)
    return 0 if record["passed"] else 1


def compressed_transport(out, staging_bytes, deadline):
    """Save original-byte gzip pieces, never re-evaluate any numeric output."""
    transport = out / "transport"
    transport.mkdir(mode=0o700)
    sources = sorted((out / "calculation").glob("*.json"))
    sources += [p for p in (out / "stdout.txt", out / "stderr.txt") if p.is_file()]
    records = []
    payload = inventory(out, staging_bytes)["payload_bytes"] + staging_bytes
    for index, path in enumerate(sources):
        need(time.monotonic() < deadline, "deadline before gzip finalization")
        raw = read(path, PROMPT_LIMIT if path.parent.name == "calculation" else LOG_LIMIT)
        buffer = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0) as archive:
            archive.write(raw)
        encoded = buffer.getvalue()
        need(gzip.decompress(encoded) == raw, "gzip did not preserve original bytes")
        need(payload + len(encoded) <= PAYLOAD_LIMIT, "raw plus gzip plus staging budget")
        parts = []
        for part, offset in enumerate(range(0, len(encoded), CHUNK_LIMIT)):
            need(time.monotonic() < deadline, "deadline during gzip publication")
            data = encoded[offset:offset + CHUNK_LIMIT]
            destination = transport / ("%04d.%04d.gzpart" % (index, part))
            write(destination, data)
            payload += len(data)
            parts.append({"path": destination.relative_to(out).as_posix(), **identity(data)})
        records.append({"raw_path": path.relative_to(out).as_posix(),
                        "raw": identity(raw), "gzip": identity(encoded), "parts": parts})
    manifest = {"schema": "hepta.bounded-partition.gzip-transport.v1",
                "compression": {"gzip_level": 9, "mtime": 0, "filename": "", "part_max_bytes": CHUNK_LIMIT},
                "original_bytes_retained": True, "numerical_reexecution": False,
                "files": records}
    manifest_raw = json_bytes(manifest)
    need(payload + len(manifest_raw) <= PAYLOAD_LIMIT, "transport manifest payload budget")
    publish(out / "transport_manifest.json", manifest)
    need(time.monotonic() <= deadline, "deadline after gzip publication")
    return {"files": len(records), "parts": sum(len(r["parts"]) for r in records),
            "manifest_identity": identity(manifest_raw)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--runner-sha256", required=True)
    parser.add_argument("--stage-manifest-sha256")
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--remaining-seconds")
    args = parser.parse_args()
    if args.child:
        return child_main(args)
    source, out = Path(args.source_dir).absolute(), Path(args.output).absolute()
    need(source == TASK / "staged" and out == TASK / "run_01"
         and source == source.resolve(strict=True) and TASK == TASK.resolve(strict=True),
         "fixed new task source/output namespace")
    out.mkdir(mode=0o700)
    record = {"schema": "hepta.bounded-partition.mac-bounded-run.v1", "passed": False,
              "child_launches": 0, "child_reaped": False, "group_absent": False,
              "wall_limit_seconds": WALL, "cleanup_limit_seconds": CLEANUP,
              "rss_limit_bytes": RSS_LIMIT, "rss_enforcement": "observed peak threshold, not a hard AS/cgroup limit",
              "affinity_enforcement": "none on ordinary Mac; child is a serial standard-library program",
              "model_or_training_executions": 0, "maximum_partition_children": 1,
              "automatic_retry": False, "fixed_mesh_refinements": 0,
              "clock_scope": "parent_process_local_monotonic_whole_phase_authority",
              "parent_start_monotonic": START, "parent_deadline_monotonic": START + WALL}
    child = None
    usage = None
    logs = []
    before = {}
    own = None
    staging_bytes = 0
    staging_before = {}
    deadline = START + WALL
    try:
        need(sys.version_info[:3] == (3, 9, 6) and sys.platform == "darwin"
             and sys.flags.isolated == 1 and sys.flags.optimize == 0, "frozen Mac interpreter profile")
        own = read(Path(__file__))
        need(identity(own)["sha256"] == args.runner_sha256, "supervisor source identity")
        need(args.stage_manifest_sha256 is not None, "external stage manifest SHA required")
        record["stage_source_identities"] = stage_identity(source, args.stage_manifest_sha256)
        staging_before = staging_inventory(out)
        staging_bytes = sum(item["bytes"] for item in staging_before.values())
        record["staging_before"] = staging_before
        record["retained_staging_bytes"] = staging_bytes
        snapshot = out / "source_snapshot"
        snapshot.mkdir(mode=0o700)
        for name, pin in PINS.items():
            raw = read(source / name)
            need(identity(raw) == pin, "pinned source: " + name)
            before[name] = identity(raw)
            write(snapshot / name, raw)
        need(sum(v["bytes"] for v in before.values()) + len(own) <= 1024**2, "source byte budget")
        write(snapshot / "bounded_runner.py", own)
        record["source_before"] = before
        record["runner_source"] = identity(own)
        for name in ("stdout.txt", "stderr.txt"):
            fd = os.open(str(out / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            logs.append(os.fdopen(fd, "wb", buffering=0))
        need(time.monotonic() < deadline, "deadline before child")
        remaining_seconds = deadline - time.monotonic()
        need(math.isfinite(remaining_seconds) and 0 < remaining_seconds <= WALL,
             "positive remaining duration before child")
        record["child_remaining_seconds_sent"] = remaining_seconds
        command = ["/usr/bin/python3", "-I", "-B", str(snapshot / "bounded_runner.py"),
                   "--child", "--source-dir", str(snapshot), "--output", str(out / "calculation"),
                   "--runner-sha256", args.runner_sha256, "--remaining-seconds", str(remaining_seconds)]
        env = os.environ.copy()
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
              start_new_session=True, close_fds=True, preexec_fn=child_limits, env=env)
        record["child_launches"], record["child_pid"] = 1, child.pid
        while True:
            usage = observe(child)
            if usage is not None:
                record["child_reaped"] = True
                break
            need(time.monotonic() < deadline, "whole-phase wall deadline")
            need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "child log cap")
            time.sleep(0.02)
        need(time.monotonic() <= deadline, "late completion observed")
        need(child.returncode == 0, "verifier nonzero exit")
        need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "final child log cap")
        need(not alive(child.pid), "owned group survived leader")
        record["group_absent"] = True
        need(usage.ru_maxrss <= RSS_LIMIT, "observed child RSS threshold")
        result = json.loads(read(out / "calculation" / "result.json", RESULT_LIMIT))
        record["coverage"] = validate(result, out / "calculation")
        child_record = json.loads(read(out / "calculation" / "child_receipt.json"))
        need(child_record["passed"] is True and child_record["source_before"] == PINS
             and child_record["source_after"] == PINS
             and len(child_record["completed_prompts"]) == 16, "child final source and prefix closure")
        record["child_receipt_identity"] = identity(read(out / "calculation" / "child_receipt.json"))
        started = json.loads(read(out / "calculation" / "started.json"))
        need(started["cpu"] == [180, 181] and started["core"] == [0, 0]
             and started["nice"] == 15 and started["isolated"] == 1 and started["optimize"] == 0,
             "observed child resources")
        need(started["inherited_remaining_seconds"] == record["child_remaining_seconds_sent"]
             and started["local_deadline_monotonic"] == started["local_start_monotonic"] + remaining_seconds
             and started["clock_scope"] == "child_process_local_rebase_parent_whole_phase_is_authority",
             "observed child process-local clock contract")
        record["child_observed"] = started
        record["passed"] = True
    except BaseException as error:
        record["error_type"], record["error"] = type(error).__name__, str(error)
        record["traceback"] = traceback.format_exc()
    finally:
        if child is not None:
            cleanup_start = time.monotonic()
            cleanup_deadline = cleanup_start + CLEANUP
            try:
                if alive(child.pid):
                    record["passed"] = False
                    record["cleanup_signal"] = "SIGKILL"
                    os.killpg(child.pid, signal.SIGKILL)
                while time.monotonic() <= cleanup_deadline:
                    if usage is None:
                        usage = observe(child)
                        record["child_reaped"] = usage is not None
                    if record["child_reaped"] and not alive(child.pid):
                        record["group_absent"] = True
                        break
                    time.sleep(min(0.02, max(0.0, cleanup_deadline - time.monotonic())))
                need(record["child_reaped"] and record["group_absent"]
                     and time.monotonic() <= cleanup_deadline, "original group cleanup not verified")
            except BaseException as error:
                record["passed"] = False
                record["cleanup_error"] = type(error).__name__ + ": " + str(error)
            record["cleanup_elapsed_seconds"] = time.monotonic() - cleanup_start
            record["returncode"] = child.returncode
        for f in logs:
            try:
                os.fsync(f.fileno())
                f.close()
            except BaseException as error:
                record["passed"] = False
                record["log_error"] = type(error).__name__ + ": " + str(error)
        if usage is not None:
            record["child_usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                "cpu_seconds": usage.ru_utime + usage.ru_stime, "peak_rss_bytes": usage.ru_maxrss,
                "rss_units": "Darwin ru_maxrss bytes"}
            if usage.ru_maxrss > RSS_LIMIT:
                record["passed"] = False
        try:
            after = {name: identity(read(source / name)) for name in PINS}
            snapshots = {name: identity(read(out / "source_snapshot" / name)) for name in PINS}
            need(before == after == snapshots, "original/snapshot source changed")
            need(own is not None and read(Path(__file__)) == own
                 and read(out / "source_snapshot" / "bounded_runner.py") == own, "supervisor changed")
            record["source_after"] = after
            need(staging_inventory(out) == staging_before, "retained staging changed")
        except BaseException as error:
            record["passed"] = False
            record["source_error"] = type(error).__name__ + ": " + str(error)
        if record.get("group_absent") is True and (out / "calculation").is_dir():
            try:
                record["compressed_transport"] = compressed_transport(out, staging_bytes, deadline)
            except BaseException as error:
                record["passed"] = False
                record["transport_error"] = type(error).__name__ + ": " + str(error)
        else:
            record["compressed_transport_skipped"] = "no verified quiescent calculation"
        try:
            inv = inventory(out, staging_bytes)
            publish(out / "artifact_manifest.json", inv)
        except BaseException as error:
            record["passed"] = False
            record["inventory_error"] = type(error).__name__ + ": " + str(error)
        record["log_bytes"] = {name: (out / name).stat().st_size for name in ("stdout.txt", "stderr.txt")
                               if (out / name).is_file()}
        if any(size > LOG_LIMIT for size in record["log_bytes"].values()):
            record["passed"] = False
            record["log_limit_exceeded"] = True
        parent_usage = resource.getrusage(resource.RUSAGE_SELF)
        record["parent_peak_rss_bytes_before_receipt"] = parent_usage.ru_maxrss
        record["parent_cpu_seconds_before_receipt"] = parent_usage.ru_utime + parent_usage.ru_stime
        if parent_usage.ru_maxrss > RSS_LIMIT:
            record["passed"] = False
        record["elapsed_before_receipt_seconds"] = time.monotonic() - START
        if time.monotonic() > deadline:
            record["passed"] = False
            record["late_publication"] = True
        publish(out / "receipt.json", record)
        if time.monotonic() > deadline and record["passed"]:
            record["passed"] = False
            record["late_publication"] = True
            publish(out / "receipt.json", record, failure_replace=True)
    final_usage = resource.getrusage(resource.RUSAGE_SELF)
    if final_usage.ru_maxrss > RSS_LIMIT and record["passed"]:
        record["passed"], record["parent_rss_exceeded_after_receipt"] = False, True
        publish(out / "receipt.json", record, failure_replace=True)
    print(json.dumps({"passed": record["passed"], "elapsed_seconds": time.monotonic() - START,
                      "parent_peak_rss_bytes_at_summary": final_usage.ru_maxrss,
                      "parent_cpu_seconds_at_summary": final_usage.ru_utime + final_usage.ru_stime,
                      "receipt": str(out / "receipt.json")}), flush=True)
    after_stdout_usage = resource.getrusage(resource.RUSAGE_SELF)
    if record["passed"] and (time.monotonic() > deadline or after_stdout_usage.ru_maxrss > RSS_LIMIT):
        record["passed"], record["late_or_rss_after_stdout"] = False, True
        publish(out / "receipt.json", record, failure_replace=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
