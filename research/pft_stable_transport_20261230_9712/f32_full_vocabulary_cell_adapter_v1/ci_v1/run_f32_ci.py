#!/usr/bin/env python3
"""One source-pinned CI build and nine synthetic Rust tests; no product registration."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time
import tomllib

SCHEMA = "pft.f32-vocabulary.ci.v1"
BASIS = "92d7285263766dce888f7d18ec46f4e5f1960fa1"
BASE = "research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1"
MAX_WORK_BYTES = 1024 * 1024 * 1024
MAX_FILES = 20000
MAX_RECEIPT = 1024 * 1024
TEST_NAMES = (
    "absolute_patch_preserves_every_other_row_and_does_not_accumulate",
    "payload_and_late_geometry_failures_are_rejected",
    "route_zero_preserves_complete_logits_and_uses_parent",
    "route_one_uses_absolute_rows_and_duplicate_never_dispatches",
    "invalid_query_falls_back_but_gate_errors_never_run_head",
    "returned_bad_body_and_head_payloads_survive_validation_failure",
    "live_fences_block_or_keep_raw_output_without_acceptance",
    "indeterminate_retention_stays_pending_without_second_dispatch",
    "bundle_and_token_changes_are_rejected_before_owner_admission",
)
R = {"schema": SCHEMA, "status": "entered", "stages": [],
     "calls": {"cargo_fetch_attempted": 0, "cargo_build_attempted": 0,
               "test_binary_attempted": 0},
     "io": {"reads_attempted": 0, "reads_returned": 0, "read_bytes": 0,
            "reads_validated": 0, "writes_attempted": 0, "writes_completed": 0,
            "write_bytes": 0},
     "production_before": [], "production_after": [],
     "candidate_before": [], "candidate_after": [], "ci_before": [], "ci_after": [],
     "staged_sources": [], "staged_sources_after": [],
     "dependency_archives": [], "compiled_packages": [],
     "network_wire_bytes": None, "checkout_cost": None, "artifact_upload_cost": None}
OUT = None
WORK = None
CPU = None


class Stop(RuntimeError):
    pass


def need(ok, code):
    if not ok:
        raise Stop(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, cap):
    R["io"]["reads_attempted"] += 1
    need(not path.is_symlink(), "SYMLINK_INPUT")
    with path.open("rb") as fd:
        need(stat.S_ISREG(os.fstat(fd.fileno()).st_mode), "NONREGULAR_INPUT")
        raw = fd.read(cap + 1)
        R["io"]["reads_returned"] += 1
        R["io"]["read_bytes"] += len(raw)
    need(len(raw) <= cap, "READ_CAP")
    return raw


def checked(path, pin):
    raw = read(path, pin["bytes"])
    need(len(raw) == pin["bytes"], "INPUT_SIZE")
    if "sha256" in pin:
        need(sha(raw) == pin["sha256"], "INPUT_SHA256")
    if "git_blob" in pin:
        framed = b"blob " + str(len(raw)).encode() + b"\0" + raw
        need(hashlib.sha1(framed).hexdigest() == pin["git_blob"], "INPUT_GIT_BLOB")
    R["io"]["reads_validated"] += 1
    return raw


def put(path, raw):
    R["io"]["writes_attempted"] += 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as fd:
        n = fd.write(raw)
        R["io"]["write_bytes"] += n
        need(n == len(raw), "SHORT_WRITE")
        fd.flush()
        os.fsync(fd.fileno())
    R["io"]["writes_completed"] += 1


def stage(path, raw):
    put(path, raw)
    pin = {"path": str(path.relative_to(WORK)), "bytes": len(raw), "sha256": sha(raw)}
    R["staged_sources"].append(pin)
    checked(path, pin)


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def checkpoint(tag):
    raw = json_bytes(R)
    need(len(raw) <= MAX_RECEIPT, "CHECKPOINT_CAP")
    put(OUT / (tag + ".json"), raw)


def disk_bytes(root):
    total = count = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = Path(parent) / name
            st = p.lstat()
            need(not stat.S_ISLNK(st.st_mode), "WORK_SYMLINK")
            count += 1
            need(count <= MAX_FILES, "WORK_FILE_CAP")
            if stat.S_ISREG(st.st_mode):
                total += st.st_size
                need(total <= MAX_WORK_BYTES, "WORK_BYTE_CAP")
    return total


def child_limits(cpu, memory, fsize):
    os.sched_setaffinity(0, {CPU})
    resource.setrlimit(resource.RLIMIT_CPU, cpu)
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


def signal_owned(proc, root_reaped, rec):
    if proc is not None and not root_reaped:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
            rec["group_kill_sent"] = True
        except ProcessLookupError:
            pass
        except OSError as exc:
            rec.setdefault("cleanup_errors", []).append(type(exc).__name__)
    # Subreaper children are owned by this Python process. A pidfd prevents PID reuse.
    try:
        path = Path("/proc/self/task") / str(os.getpid()) / "children"
        ids = path.read_text().split()
        need(len(ids) <= 256, "OWNED_CHILD_CAP")
        for item in ids:
            pid = int(item)
            fd = None
            try:
                fd = os.pidfd_open(pid, 0)
                status_text = Path("/proc") / item / "status"
                parents = [line.split()[1] for line in status_text.read_text().splitlines()
                           if line.startswith("PPid:")]
                if parents == [str(os.getpid())]:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                    rec["owned_pidfd_signals"] += 1
            except ProcessLookupError:
                pass
            except OSError as exc:
                rec.setdefault("cleanup_errors", []).append(type(exc).__name__)
            finally:
                if fd is not None:
                    os.close(fd)
    except Exception as exc:
        rec.setdefault("cleanup_errors", []).append(type(exc).__name__)


def record_reap(rec, pid, code, usage):
    rec["observed_reaped_cpu_seconds"] += usage.ru_utime + usage.ru_stime
    rec["observed_reaped_maxrss_kib"] = max(rec["observed_reaped_maxrss_kib"], usage.ru_maxrss)
    if sum(len(x["reaped"]) for x in R["stages"]) < 256:
        rec["reaped"].append({"pid": pid, "exit_code": code,
            "user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
            "maxrss_kib": usage.ru_maxrss})
    else:
        rec["reaped_records_overflow"] = rec.get("reaped_records_overflow", 0) + 1
        rec["failure"] = "REAPED_RECEIPT_CAP"


def run(tag, argv, env, cwd, wall, cpu, memory, log_cap, fsize):
    """One Popen; pipes; wait4; no retry. The final cost is null unless all children are reaped."""
    rec = {"name": tag, "argv": argv, "popen_attempted": 0, "popen_returned": 0,
           "exit_code": None, "terminal_unknown": False, "complete_child_cost_available": False,
           "cpu_seconds": None, "maxrss_kib": None, "observed_reaped_cpu_seconds": 0.0,
           "observed_reaped_maxrss_kib": 0, "reaped": [], "stdout_bytes_seen": 0,
           "stderr_bytes_seen": 0, "retained_bytes": 0, "all_pipes_eof": False,
           "group_kill_sent": False, "owned_pidfd_signals": 0, "failure": None,
           "limits": {"wall_seconds": wall, "cleanup_seconds": 5, "cpu_per_process": list(cpu),
                      "as_per_process_bytes": memory, "log_combined_bytes": log_cap,
                      "fsize_per_file_bytes": fsize, "affinity": [CPU]}}
    R["stages"].append(rec)
    proc = None
    root_reaped = False
    empty = False
    eof_labels = set()
    outputs = {}
    hashes = {}
    sel = selectors.DefaultSelector()
    started = time.monotonic()
    cleanup_deadline = None
    next_disk = started + 1.0
    try:
        for label in ("stdout", "stderr"):
            outputs[label] = (OUT / (tag + "." + label + ".log")).open("xb")
            hashes[label] = hashlib.sha256()
        rec["popen_attempted"] = 1
        rec["terminal_unknown"] = True  # Cleared only after wait4 plus ECHILD.
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True, close_fds=True,
                                preexec_fn=lambda: child_limits(cpu, memory, fsize))
        rec["popen_returned"] = 1
        rec["pid"] = proc.pid
        for label in ("stdout", "stderr"):
            pipe = getattr(proc, label)
            os.set_blocking(pipe.fileno(), False)
            sel.register(pipe, selectors.EVENT_READ, label)
        while True:
            now = time.monotonic()
            if rec["failure"] is None and now - started > wall:
                rec["failure"] = "WALL_DEADLINE"
            if now >= next_disk and rec["failure"] is None:
                try:
                    rec["observed_work_bytes"] = disk_bytes(WORK)
                except Exception as exc:
                    rec["failure"] = str(exc) if isinstance(exc, Stop) else type(exc).__name__
                next_disk = now + 1.0
            if rec["failure"] is not None and cleanup_deadline is None:
                cleanup_deadline = now + 5.0
                signal_owned(proc, root_reaped, rec)
            for key, _ in sel.select(0.025):
                block = os.read(key.fileobj.fileno(), 65536)
                label = key.data
                if not block:
                    eof_labels.add(label)
                    sel.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                rec[label + "_bytes_seen"] += len(block)
                room = max(0, log_cap - rec["retained_bytes"])
                kept = block[:room]
                written = outputs[label].write(kept)
                hashes[label].update(kept[:written])
                rec["retained_bytes"] += written
                need(written == len(kept), "SHORT_LOG_WRITE")
                if len(kept) != len(block):
                    rec["failure"] = "LOG_CAP_TRUNCATED"
            while True:
                try:
                    pid, status_code, usage = os.wait4(-1, os.WNOHANG)
                except ChildProcessError:
                    empty = True
                    break
                if pid == 0:
                    empty = False
                    break
                code = os.waitstatus_to_exitcode(status_code)
                record_reap(rec, pid, code, usage)
                if pid == proc.pid:
                    root_reaped = True
                    rec["exit_code"] = code
                    proc.returncode = code
            if root_reaped and empty and not sel.get_map():
                break
            if cleanup_deadline is not None and time.monotonic() >= cleanup_deadline:
                break
    except BaseException as exc:
        rec["failure"] = type(exc).__name__
        if proc is not None:
            signal_owned(proc, root_reaped, rec)
            deadline = time.monotonic() + 5.0
            # Exception cleanup does not claim complete pipe retention.
            while time.monotonic() < deadline:
                try:
                    pid, status_code, usage = os.wait4(-1, os.WNOHANG)
                except ChildProcessError:
                    empty = True
                    break
                if pid:
                    code = os.waitstatus_to_exitcode(status_code)
                    record_reap(rec, pid, code, usage)
                    if pid == proc.pid:
                        root_reaped = True
                        rec["exit_code"] = code
                        proc.returncode = code
                else:
                    time.sleep(0.025)
    finally:
        rec["wall_seconds_to_cleanup_end"] = time.monotonic() - started
        rec["all_pipes_eof"] = eof_labels == {"stdout", "stderr"}
        for key in list(sel.get_map().values()):
            sel.unregister(key.fileobj)
            key.fileobj.close()
        sel.close()
        for label, fd in outputs.items():
            try:
                fd.flush()
                os.fsync(fd.fileno())
            except OSError as exc:
                rec["failure"] = rec["failure"] or "LOG_WRITE_FAILURE"
                rec.setdefault("log_errors", []).append(type(exc).__name__)
            finally:
                try:
                    fd.close()
                except OSError as exc:
                    rec["failure"] = rec["failure"] or "LOG_CLOSE_FAILURE"
                    rec.setdefault("log_errors", []).append(type(exc).__name__)
            rec[label + "_retained_sha256"] = hashes[label].hexdigest()
            try:
                raw_log = read(OUT / (tag + "." + label + ".log"), log_cap)
                rec[label + "_file_bytes"] = len(raw_log)
                rec[label + "_file_sha256"] = sha(raw_log)
                need(sha(raw_log) == hashes[label].hexdigest(), "LOG_FILE_HASH")
            except Exception as exc:
                rec["failure"] = rec["failure"] or "LOG_READBACK_FAILURE"
                rec.setdefault("log_errors", []).append(type(exc).__name__)
        complete = root_reaped and empty
        rec["terminal_unknown"] = bool(rec["popen_attempted"] and not complete)
        rec["complete_child_cost_available"] = complete
        if complete:
            rec["cpu_seconds"] = rec["observed_reaped_cpu_seconds"]
            rec["maxrss_kib"] = rec["observed_reaped_maxrss_kib"]
        elif not rec["popen_attempted"]:
            rec["cpu_seconds"] = 0.0
        checkpoint("stage_%02d_%s" % (len(R["stages"]), tag))
    return rec


def passed(rec):
    need(rec["failure"] is None and rec["exit_code"] == 0 and
         rec["all_pipes_eof"] and rec["complete_child_cost_available"], "STAGE_FAILED_" + rec["name"])


def log_text(tag, cap=65536):
    return read(OUT / (tag + ".stdout.log"), cap).decode("utf-8", "strict")


def env_base():
    env = {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "TERM": "dumb", "RUST_BACKTRACE": "0", "NO_COLOR": "1",
           "TMPDIR": str(WORK / "tmp")}
    for name in ("HOME", "RUSTUP_HOME"):
        if name in os.environ:
            env[name] = os.environ[name]  # Preserve the actual runtime value; never repurpose it.
    return env


def short(tag, argv, env):
    rec = run(tag, argv, env, WORK, 15, (5, 10), 512 << 20, 65536, 1 << 20)
    passed(rec)
    return log_text(tag).strip()


def source_pass(root, items, dest_records, copy_to=None):
    for pin in items:
        raw = checked(root / pin["path"], pin)
        dest_records.append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw),
                             "git_blob": pin.get("git_blob")})
        if copy_to is not None:
            relative = pin["path"].removeprefix("codex-rs/")
            if relative.startswith(("hepta-types/", "utils/hia-native/")):
                stage(copy_to / relative, raw)


def dependency_inventory(cargo_home, allowed):
    found = []
    seen = set()
    R["dependency_archives"] = found
    for p in sorted((cargo_home / "registry" / "cache").glob("*/*.crate")):
        need(len(p.name) <= 128 and p.name.isascii(), "REGISTRY_FILENAME_CAP")
        raw = read(p, 32 << 20)
        digest = sha(raw)
        pin = allowed.get(p.name)
        item = {"file": p.name, "bytes": len(raw), "sha256": digest, "identity_validated": False}
        found.append(item)  # Keep the returned bytes' identity before the acceptance gate.
        need(len(found) <= 17 and p.name not in seen, "REGISTRY_ARCHIVE_COUNT")
        seen.add(p.name)
        need(pin is not None and digest == pin, "REGISTRY_ARCHIVE_IDENTITY")
        item["identity_validated"] = True
    R["dependency_archive_bytes_retained"] = sum(x["bytes"] for x in found)
    R["dependency_bytes_scope"] = "compressed cached crate bodies; excludes index, TLS/HTTP and checkout traffic"
    R["cargo_home_logical_bytes"] = disk_bytes(cargo_home)


def main():
    global OUT, WORK, CPU
    started = time.monotonic()
    ap = argparse.ArgumentParser()
    ap.add_argument("--event-root", type=Path, required=True)
    ap.add_argument("--production-root", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    OUT = args.output.resolve()
    WORK = args.work.resolve()
    need(all(len(str(p.resolve())) <= 512 for p in (OUT, WORK, args.event_root, args.production_root)), "ROOT_PATH_CAP")
    OUT.mkdir(parents=True, exist_ok=False)
    code = 1
    originals = None
    candidate = None
    cargo_home = None
    registry_allowed = None
    iso = None
    try:
        need(sys.version_info >= (3, 11) and platform.system() == "Linux" and
             platform.machine() == "x86_64", "HOST_PROFILE")
        need(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "RUN_ATTEMPT")
        need(re.fullmatch(r"[0-9]+", os.environ.get("GITHUB_RUN_ID", "")) is not None, "RUN_ID")
        need(re.fullmatch(r"[0-9a-f]{40}", os.environ.get("GITHUB_SHA", "")) is not None, "EVENT_SHA")
        R["run_id"] = os.environ["GITHUB_RUN_ID"]
        R["event_sha"] = os.environ["GITHUB_SHA"]
        R["runner_image"] = {}
        for key in ("ImageOS", "ImageVersion"):
            value = os.environ.get(key)
            need(value is None or (len(value) <= 128 and value.isascii()), "IMAGE_METADATA_CAP")
            R["runner_image"][key] = value
        need(len(sys.version) <= 1024 and sys.version.isascii(), "PYTHON_METADATA_CAP")
        R["python"] = sys.version
        CPU = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {CPU})
        need(hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"), "PIDFD_REQUIRED")
        libc = ctypes.CDLL(None, use_errno=True)
        need(libc.prctl(36, 1, 0, 0, 0) == 0, "SUBREAPER_REQUIRED")
        WORK.mkdir(parents=True, exist_ok=False)
        (WORK / "tmp").mkdir()
        ci = args.event_root.resolve() / BASE / "ci_v1"
        candidate = args.event_root.resolve() / BASE
        freeze = json.loads(read(ci / "SOURCE_FREEZE_V1.json", 65536))
        for pin in freeze["files"]:
            raw = checked(args.event_root.resolve() / pin["path"], pin)
            R["ci_before"].append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw)})
        inputs = json.loads(read(ci / "SOURCE_INPUTS.json", 65536))
        need(inputs["production_commit"] == BASIS, "PRODUCTION_COMMIT_PIN")
        originals = inputs["production_files"]
        R["production_declared_toolchain"] = "1.96.0"
        R["production_commit"] = BASIS
        R["source_materialization_expected_bytes"] = inputs["selected_production_bytes"]
        iso = WORK / "isolated"
        iso.mkdir()
        source_pass(args.production_root.resolve(), originals, R["production_before"], iso)
        for pin in inputs["candidate_files"]:
            raw = checked(candidate / pin["path"], pin)
            R["candidate_before"].append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw)})
            relative = pin["path"].removeprefix("candidate/")
            stage(iso / "hepta-types" / relative, raw)
        workspace = read(ci / "MINIMAL_WORKSPACE.toml", 8192)
        lock = read(ci / "Cargo.lock", 8192)
        stage(iso / "Cargo.toml", workspace)
        stage(iso / "Cargo.lock", lock)
        original_lock = checked(args.production_root / "codex-rs/Cargo.lock",
                                next(x for x in originals if x["path"] == "codex-rs/Cargo.lock"))
        old_packages = tomllib.loads(original_lock.decode())["package"]
        projected = tomllib.loads(lock.decode())["package"]
        registry = [p for p in projected if "source" in p]
        need(len(projected) == 19 and len(registry) == 17, "LOCK_COUNTS")
        for p in registry:
            need(p["source"] == "registry+https://github.com/rust-lang/crates.io-index" and
                 any(q.get("name") == p["name"] and q.get("version") == p["version"] and
                     q.get("source") == p["source"] and q.get("checksum") == p["checksum"]
                     for q in old_packages), "LOCK_PROJECTION_IDENTITY")
        registry_allowed = {p["name"] + "-" + p["version"] + ".crate": p["checksum"] for p in registry}
        put(OUT / "ORIGINAL_Cargo.lock", original_lock)
        put(OUT / "SCOPED_Cargo.lock", lock)
        put(OUT / "MINIMAL_WORKSPACE.toml", workspace)
        put(OUT / "ORIGINAL_hepta_types_Cargo.toml",
            checked(args.production_root / "codex-rs/hepta-types/Cargo.toml",
                    next(x for x in originals if x["path"] == "codex-rs/hepta-types/Cargo.toml")))
        base_env = env_base()
        rustup = shutil.which("rustup")
        need(rustup is not None, "PREINSTALLED_RUSTUP_MISSING")
        # "which" is read-only: an absent installed stable toolchain is a terminal failure.
        rustc = short("locate_rustc", [rustup, "which", "--toolchain", "stable", "rustc"], base_env)
        cargo = short("locate_cargo", [rustup, "which", "--toolchain", "stable", "cargo"], base_env)
        need(all(len(p) <= 4096 and re.fullmatch(r"/[A-Za-z0-9_./+-]+", p) for p in (rustc, cargo)), "TOOLCHAIN_PATH_CAP")
        need(Path(rustc).is_absolute() and Path(cargo).is_absolute() and
             Path(rustc).parent == Path(cargo).parent, "TOOLCHAIN_PATH")
        rustcv = short("rustc_version", [rustc, "-vV"], base_env)
        cargov = short("cargo_version", [cargo, "-vV"], base_env)
        need(all(len(v) <= 8192 and v.isascii() for v in (rustcv, cargov)), "TOOLCHAIN_METADATA_CAP")
        release = re.search(r"(?m)^release: ([0-9]+)\.([0-9]+)\.([0-9]+)$", rustcv)
        need(release is not None and tuple(map(int, release.groups())) >= (1, 96, 0), "RUSTC_VERSION")
        need("host: x86_64-unknown-linux-gnu" in rustcv, "RUSTC_HOST")
        R["rustc"] = {"version": rustcv, "bytes": Path(rustc).stat().st_size,
                      "sha256": sha(read(Path(rustc), 128 << 20))}
        R["cargo"] = {"version": cargov, "bytes": Path(cargo).stat().st_size,
                     "sha256": sha(read(Path(cargo), 128 << 20))}
        R["toolchain_scope"] = "preinstalled stable compatibility build; not claimed to reproduce declared Rust 1.96.0"
        cargo_home = WORK / "cargo-home"
        cargo_home.mkdir()
        target = WORK / "target"
        target.mkdir()
        env = dict(base_env, CARGO_HOME=str(cargo_home), CARGO_TARGET_DIR=str(target),
                   CARGO_NET_RETRY="0", CARGO_HTTP_TIMEOUT="20", CARGO_TERM_COLOR="never",
                   CARGO_REGISTRIES_CRATES_IO_PROTOCOL="sparse", CARGO_BUILD_JOBS="1", RUSTC=rustc)
        checkpoint("prepared")
        R["calls"]["cargo_fetch_attempted"] += 1
        fetch = run("dependency_fetch", [cargo, "fetch", "--locked", "--target",
                    "x86_64-unknown-linux-gnu"], env, iso, 60, (15, 20), 512 << 20, 4 << 20, 32 << 20)
        dependency_inventory(cargo_home, registry_allowed)
        need(read(iso / "Cargo.lock", 8192) == lock, "LOCK_CHANGED_AFTER_FETCH")
        passed(fetch)
        offline = dict(env, CARGO_NET_OFFLINE="true")
        R["calls"]["cargo_build_attempted"] += 1
        build = run("compile", [cargo, "test", "--locked", "--offline", "-p", "codex-hepta-types",
                    "--no-default-features", "--test", "f32_vocab_boundary", "--no-run", "--jobs", "1",
                    "--message-format=json-render-diagnostics"], offline, iso, 150,
                    (120, 125), 2 << 30, 8 << 20, 256 << 20)
        passed(build)
        binary = []
        versions = {p["name"]: p["version"] for p in projected}
        observed = set()
        for line in log_text("compile", 8 << 20).splitlines():
            message = json.loads(line)
            if message.get("reason") != "compiler-artifact":
                continue
            match = re.search(r"#([^#@]+)@([^#@]+)$", message.get("package_id", ""))
            need(match is not None and versions.get(match[1]) == match[2], "COMPILED_PACKAGE_ID")
            name = match[1]
            need(name != "codex-utils-hia-native", "UNEXPECTED_NATIVE_FEATURE")
            observed.add(name)
            artifact_record = {"package": name, "version": match[2],
                "target": message["target"]["name"], "features": message["features"],
                "kind": message["target"]["kind"], "profile": message["profile"]}
            need(len(R["compiled_packages"]) < 64 and len(json_bytes(artifact_record)) <= 2048,
                 "COMPILE_METADATA_CAP")
            R["compiled_packages"].append(artifact_record)
            if name == "codex-hepta-types":
                need(message["features"] == [], "TYPES_FEATURES_CHANGED")
            if name == "sha2":
                need("asm" in message["features"], "PRODUCTION_SHA2_ASM_NOT_ENABLED")
            if (name == "codex-hepta-types" and message["target"]["name"] == "f32_vocab_boundary"
                    and message["target"]["kind"] == ["test"] and message.get("executable")):
                binary.append(Path(message["executable"]).resolve())
        need({"codex-hepta-types", "sha2", "sha2-asm", "pretty_assertions"} <= observed, "REQUIRED_REAL_DEPENDENCIES")
        need(len(binary) == 1 and binary[0].is_relative_to(target.resolve()) and
             binary[0].is_file() and not binary[0].is_symlink(), "UNIQUE_TEST_EXECUTABLE")
        R["test_binary"] = {"bytes": binary[0].stat().st_size, "sha256": sha(read(binary[0], 128 << 20))}
        R["calls"]["test_binary_attempted"] += 1
        test = run("synthetic_tests", [str(binary[0]), "--test-threads=1", "--nocapture"],
                   base_env, iso, 120, (90, 95), 256 << 20, 8 << 20, 0)
        passed(test)
        text = log_text("synthetic_tests", 8 << 20)
        names = re.findall(r"(?m)^test cell_f32_vocab::tests::([a-z0-9_]+) \.\.\. ok$", text)
        need(set(names) == set(TEST_NAMES) and len(names) == 9, "NINE_EXACT_TEST_NAMES")
        need("test result: ok. 9 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" in text,
             "TEST_TERMINAL_SUMMARY")
        R["tests_passed"] = 9
        R["status"] = "completed_passed"
        code = 0
    except BaseException as exc:
        R["status"] = "failed"
        R["error"] = {"type": type(exc).__name__, "code": str(exc) if isinstance(exc, Stop) else None}
    finally:
        try:
            for pin in R["ci_before"]:
                raw = checked(args.event_root.resolve() / pin["path"], pin)
                R["ci_after"].append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw)})
            need(R["ci_before"] == R["ci_after"], "CI_AFTER_MISMATCH")
            for pin in R["staged_sources"]:
                raw = checked(WORK / pin["path"], pin)
                R["staged_sources_after"].append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw)})
            need(R["staged_sources_after"] == R["staged_sources"], "STAGED_SOURCE_AFTER_MISMATCH")
            if originals is not None:
                source_pass(args.production_root.resolve(), originals, R["production_after"])
                need(R["production_after"] == R["production_before"], "PRODUCTION_AFTER_MISMATCH")
            if candidate is not None and originals is not None:
                for pin in inputs["candidate_files"]:
                    raw = checked(candidate / pin["path"], pin)
                    R["candidate_after"].append({"path": pin["path"], "bytes": len(raw), "sha256": sha(raw)})
                need(R["candidate_after"] == R["candidate_before"], "CANDIDATE_AFTER_MISMATCH")
            if iso is not None and (iso / "Cargo.lock").exists():
                need(read(iso / "Cargo.lock", 8192) == lock, "FINAL_LOCK_CHANGED")
            if cargo_home is not None and registry_allowed is not None:
                dependency_inventory(cargo_home, registry_allowed)
            R["source_and_lock_after_verified"] = originals is not None
        except BaseException as exc:
            code = 1
            R["status"] = "failed"
            R["after_error"] = {"type": type(exc).__name__, "code": str(exc) if isinstance(exc, Stop) else None}
        self_usage = resource.getrusage(resource.RUSAGE_SELF)
        R["outer_cost_cutoff"] = "before final JSON serialization/write and final stdout; checkout/upload excluded"
        R["outer_cpu_seconds_to_cutoff"] = self_usage.ru_utime + self_usage.ru_stime
        R["outer_maxrss_kib_to_cutoff"] = self_usage.ru_maxrss
        R["outer_wall_seconds_to_cutoff"] = time.monotonic() - started
        R["io_scope"] = "source/metadata helper I/O only; excludes streamed pipe writes, subprocess I/O and final receipt"
        R["success_scope"] = "nine synthetic F32 interface tests against real default hepta-types; no model/HIA/owner/CAS/production activation"
        raw = json_bytes(R)
        try:
            need(len(raw) <= MAX_RECEIPT, "FINAL_RECEIPT_CAP")
            put(OUT / "CI_RECEIPT.json", raw)
        except BaseException as exc:
            code = 1
            R["status"] = "failed"
            R["receipt_write_error"] = type(exc).__name__
            raw = json_bytes(R)
            if len(raw) <= MAX_RECEIPT:
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
        else:
            sys.stdout.write(json.dumps({"status": R["status"], "receipt_sha256": sha(raw),
                                         "receipt_bytes": len(raw), "tests_passed": R.get("tests_passed", 0)}) + "\n")
            sys.stdout.flush()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
