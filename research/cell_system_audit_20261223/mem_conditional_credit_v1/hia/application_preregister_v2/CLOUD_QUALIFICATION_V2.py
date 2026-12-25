"""V2 isolated entry and explicit one-key child environment handoff; root GO required."""
import sys
if not {"posix", "time"} <= set(sys.builtin_module_names): raise RuntimeError("Linux builtin entry modules required")
import posix as _entry_os
import time as _entry_time
if any(m.__spec__.origin != "built-in" for m in (_entry_os, _entry_time)): raise RuntimeError("entry imports must be builtin")
_ENTRY_FLAG_NAMES = ("isolated", "ignore_environment", "no_user_site", "no_site",
                     "dont_write_bytecode", "optimize", "safe_path")
_ENTRY_FLAGS = tuple(int(getattr(sys.flags, k)) for k in _ENTRY_FLAG_NAMES)
if len(sys.argv) == 1:
    _start, _cpu = _entry_time.perf_counter_ns(), _entry_time.process_time_ns()
    _env = dict(_entry_os.environ)
    _overrides = sorted(k for k in _env if k.startswith((b"RUST", b"CARGO_", b"LD_", b"DYLD_"))
                        or (k in (b"PYTHONHOME", b"PYTHONPATH", b"PYTHONSTARTUP",
                                  b"PYTHONINSPECT", b"PYTHONOPTIMIZE") and _env[k]))
    _capsule = ",".join(map(str, (_start, _cpu, _entry_os.getpid(), _entry_os.getpgrp(), *_ENTRY_FLAGS)))
    _begin = repr({"schema": "hepta.mem.direct-quarter.isolation-begin.v2",
                   "capsule": _capsule, "entry_flags": dict(zip(_ENTRY_FLAG_NAMES, _ENTRY_FLAGS)),
                   "override_environment_keys_only": _overrides,
                   "pythonpath_present": b"PYTHONPATH" in _env, "pythonpath_bytes": len(_env.get(b"PYTHONPATH", b"")),
                   "same_pid_exec_environment_unchanged": True}) + "\n"
    print(_begin, end="", file=sys.stderr, flush=True)
    with open("MEM_DIRECT_QUARTER_ISOLATION_BEGIN.txt", "x", encoding="ascii") as _f:
        _f.write(_begin); _f.flush(); _entry_os.fsync(_f.fileno())
    _fd = _entry_os.open(".", _entry_os.O_RDONLY | _entry_os.O_DIRECTORY)
    _entry_os.fsync(_fd); _entry_os.close(_fd)
    if any(k != b"PYTHONPATH" for k in _overrides):
        raise RuntimeError("unapproved original loader/Python/Rust environment")
    if not sys.executable.startswith("/") or sys.argv[0] != __file__ or not __file__.startswith("/"):
        raise RuntimeError("exact absolute SDK wrapper entry required")
    _entry_os.execve(sys.executable,
        [sys.executable, "-I", "-S", "-B", "-u", "-X", "pycache_prefix=/dev/null", __file__,
         "--hepta-direct-quarter-isolated-v2", _capsule], _env)
    raise RuntimeError("isolation exec unexpectedly returned")
if (len(sys.argv) != 3 or sys.argv[1] != "--hepta-direct-quarter-isolated-v2"
        or _ENTRY_FLAGS != (1, 1, 1, 1, 1, 0, 1) or sys.pycache_prefix != "/dev/null"):
    raise RuntimeError("one isolated I/S/B wrapper handoff required")
_HANDOFF = tuple(int(x) for x in sys.argv[2].split(","))
if (len(_HANDOFF) != 11 or sys.argv[2] != ",".join(map(str, _HANDOFF))
        or _HANDOFF[2:4] != (_entry_os.getpid(), _entry_os.getpgrp())
        or not 0 <= _entry_time.perf_counter_ns() - _HANDOFF[0] < 300000000000
        or not 0 <= _HANDOFF[1] <= _entry_time.process_time_ns()):
    raise RuntimeError("original handoff clock/PID/group differs")
sys.dont_write_bytecode = True
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import stat
import subprocess
import tarfile
import time
import traceback

SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
BUILD_SHA = "6d648b23bfa7a50c6e126fac4265ae47a066501a1d26fe8e9380934694f79509"
LIBRARY_SHA = "aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571"
OBJECT_SHA = "d4d54fbfc7dffae146e0f5f375c52260ea0044fe58b27c8141e81f4223fb1b11"
FRAME_SHA = "fe01ddf650d2fbb5591a0b2d7c5b09646fc4df6e20e4539af614d53dcdbc44c8"
ADMISSION_SHA = "75282a3d0d66d4466a6a1c3103b5901e2ed2b17c9899f8304ef3c281434eff76"
CONTENT_SHA = "1acb96804a76797f346ae6457e04bcd126d4d1796fb0417a66038e039c430697"
INPUT_SHA = "debe8ef0f30933b8d8f4afd2a911a1a192ab8989dbeed3ff0486b61c50ef590a"
LIBRARY_BYTES = 17256
INPUT_BYTES = 48305
INPUT_EXPANDED_BYTES = 172281
NATIVE_STACK_UPPER = 4496
INPUT_NAME = "APPLICATION_INPUT_V1.tar.gz"
STATIC_DRAFT_NOT_EXECUTABLE = False
WALL_SECONDS, COMMAND_SECONDS, PARTS = 300, 150, 8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, maximum=4194304):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and 0 <= before.st_size <= maximum, "invalid retained file extent/type: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            and len(raw) == after.st_size, "file changed during read: " + str(path))
    return raw


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def document(path, value):
    put(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def load(path):
    return json.loads(read(path, 2097152))


def extract_input(raw, destination):
    destination.mkdir(mode=0o700)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        rows = archive.getmembers()
        require(len(rows) == 30 and len({x.name for x in rows}) == 30
                and sum(x.size for x in rows) == INPUT_EXPANDED_BYTES, "input archive inventory differs")
        for row in rows:
            name = Path(row.name)
            require(row.isfile() and not name.is_absolute() and ".." not in name.parts
                    and "__pycache__" not in name.parts and name.suffix != ".pyc"
                    and 0 <= row.size <= 2097152, "unsafe input archive member")
            path = destination / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            body = archive.extractfile(row).read()
            require(len(body) == row.size, "input archive extent differs")
            put(path, body)
    manifest = destination / "INPUT_CONTENT_MANIFEST_V1.json"
    require(digest(read(manifest)) == CONTENT_SHA, "input content manifest differs")
    contents = load(manifest)
    rows = contents["members"]
    require(len(rows) == 29 and len({x["path"] for x in rows}) == 29, "input content count differs")
    require({str(p.relative_to(destination)) for p in destination.rglob("*") if p.is_file()} ==
            {x["path"] for x in rows} | {"INPUT_CONTENT_MANIFEST_V1.json"}, "input content names differ")
    for row in rows:
        name = Path(row["path"])
        require(not name.is_absolute() and ".." not in name.parts, "input content path differs")
        body = read(destination / name)
        require(len(body) == row["bytes"] and digest(body) == row["sha256"], "input content bytes differ")
    return rows


def source_guard(candidate):
    manifest = candidate / "SOURCE_MANIFEST_V1.json"
    require(digest(read(manifest)) == SOURCE_SHA, "scientific manifest changed")
    rows = load(manifest)["source_files"]
    require(len(rows) == 23, "scientific source count changed")
    for row in rows:
        name = Path(row["path"])
        require(not name.is_absolute() and ".." not in name.parts, "scientific source path changed")
        raw = read(candidate / name)
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "scientific source changed")
    return rows


def qualification_environment(evidence):
    parent = dict(os.environ)
    child = {k: v for k, v in parent.items() if k != "PYTHONPATH"}
    removed = sorted(set(parent) - set(child))
    require(removed == (["PYTHONPATH"] if "PYTHONPATH" in parent else [])
            and not set(child) - set(parent) and all(parent[k] == v for k, v in child.items()),
            "only the explicitly approved child PYTHONPATH omission is permitted")
    raw = os.fsencode(parent["PYTHONPATH"]) if "PYTHONPATH" in parent else None
    encoded = lambda env: json.dumps(sorted(env.items()), ensure_ascii=True, separators=(",", ":")).encode()
    document(evidence / "CHILD_ENVIRONMENT_HANDOFF.json",
             {"schema": "hepta.mem.direct-quarter.child-environment.v2",
              "parent_environment_unchanged": True, "removed_keys": removed, "added_keys": [], "changed_surviving_keys": [],
              "parent_keys": sorted(parent), "child_keys": sorted(child), "omitted_value_bytes": len(raw) if raw is not None else None,
              "omitted_value_sha256": digest(raw) if raw is not None else None,
              "parent_environment_sha256": digest(encoded(parent)),
              "child_environment_sha256": digest(encoded(child)),
              "value_encoding": "os.fsencode; whole-map hashes use ASCII JSON of sorted items",
              "scope": "Parent remains unchanged; only the fixed qualification process receives this copy."})
    return parent, child


def command(argv, evidence, label, cap, deadline, child_env):
    require(time.perf_counter_ns() + (cap + 30) * 1000000000 < deadline,
            "original wrapper has insufficient budget; no shortened or renewed child")
    begin = time.perf_counter_ns()
    document(evidence / (label + ".BEGIN.json"),
             {"argv": [str(x) for x in argv], "cwd": str(evidence), "timeout_seconds": cap,
              "automatic_retry": False, "inherits_original_process_group": True})
    result = {"exit_code": None, "timed_out": False, "started_monotonic_ns": begin}
    with (evidence / (label + ".stdout")).open("xb") as stdout, (evidence / (label + ".stderr")).open("xb") as stderr:
        try:
            done = subprocess.run(argv, cwd=evidence, stdout=stdout, stderr=stderr,
                                  timeout=cap, check=False, env=child_env)
            result["exit_code"] = done.returncode
        except subprocess.TimeoutExpired:
            result["timed_out"] = True
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    end = time.perf_counter_ns()
    result.update(returned_monotonic_ns=end, wall_ns=end - begin)
    for name in ("stdout", "stderr"):
        raw = read(evidence / (label + "." + name))
        result[name] = {"bytes": len(raw), "sha256": digest(raw)}
    document(evidence / (label + ".RETURN.json"), result)
    require(not result["timed_out"] and result["exit_code"] == 0, label + " failed; no retry")
    return result


def inventory(root, file_count, total, per_file):
    rows = []
    if not root.exists():
        return rows
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "symlink in evidence")
        if path.is_file():
            raw = read(path, per_file)
            rows.append({"path": str(path.relative_to(root)), "bytes": len(raw), "sha256": digest(raw)})
    require(len(rows) <= file_count and sum(x["bytes"] for x in rows) <= total, "evidence envelope exceeded")
    return rows


def observed_calls(qualification, protocol):
    calls = qualification / "science/native"
    intents, returns = [], []
    for index, case_id in enumerate(protocol["frozen_native_roster"], 1):
        path = calls / case_id
        if (path / "BEGIN.json").exists():
            value = load(path / "BEGIN.json")
            require(value["case_id"] == case_id and value["index"] == index
                    and value["library"]["sha256"] == LIBRARY_SHA, "retained intent identity differs")
            intents.append(index)
        if (path / "RETURN.json").exists():
            value = load(path / "RETURN.json")
            require(index in intents and value["case_id"] == case_id and value["index"] == index
                    and value["return_confirmed"] is True and type(value["native_calls"]) is int
                    and value["native_calls"] == 1 and type(value["status_u32"]) is int
                    and 0 <= value["status_u32"] < (1 << 32)
                    and value["library"]["sha256"] == LIBRARY_SHA, "retained return identity differs")
            before = load(path / "BEGIN.json")
            require(all(value.get(k) == v for k, v in before.items()), "actual BEGIN/RETURN mismatch")
            after = [digest(read(path / (name + ".after.bin"))) for name in ("input", "output", "workspace")]
            require(after == value["after_sha256"], "retained return buffers differ")
            returns.append(index)
    require(intents == list(range(1, len(intents) + 1)), "non-prefix observed intents")
    return {"recorded_intents": len(intents), "verified_return_records": len(returns),
            "observed_unpaired_intents": len(intents) - len(returns)}


def package(evidence, work):
    rows = inventory(evidence, 8192, 33554432, 4194304)
    memory = io.BytesIO()
    with gzip.GzipFile(fileobj=memory, mode="wb", filename="", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for row in rows:
                raw = read(evidence / row["path"])
                require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "archive input changed")
                member = tarfile.TarInfo(row["path"])
                member.size, member.mode, member.mtime = len(raw), 0o600, 0
                archive.addfile(member, io.BytesIO(raw))
    raw = memory.getvalue()
    require(PARTS <= len(raw) <= 33554432, "archive extent exceeds eight file-size bounds")
    parts = []
    for index in range(PARTS):
        block = raw[len(raw) * index // PARTS:len(raw) * (index + 1) // PARTS]
        name = f"MEM_DIRECT_QUARTER_QUAL_RAW.part{index:03}"
        require(0 < len(block) <= 4194304, "archive part too large")
        put(work / name, block)
        parts.append({"path": name, "bytes": len(block), "sha256": digest(block)})
    require(b"".join(read(work / x["path"]) for x in parts) == raw, "archive reconstruction differs")
    require(inventory(evidence, 8192, 33554432, 4194304) == rows, "evidence changed while archiving")
    return {"bytes": len(raw), "sha256": digest(raw), "parts": parts, "members": rows}


def main():
    started, own_cpu = _HANDOFF[:2]
    deadline = started + WALL_SECONDS * 1000000000
    children0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.umask(0o077)
    work = Path.cwd().resolve()
    evidence = work / "mem_direct_quarter_qualification_evidence"
    evidence.mkdir(mode=0o700)
    put(evidence / "ISOLATION_BEGIN.txt", read(work / "MEM_DIRECT_QUARTER_ISOLATION_BEGIN.txt", 16384))
    document(evidence / "ISOLATION_AFTER.json",
             {"original_flags": dict(zip(_ENTRY_FLAG_NAMES, _HANDOFF[4:])),
              "actual_flags": dict(zip(_ENTRY_FLAG_NAMES, _ENTRY_FLAGS)),
              "original_clock_ns": started, "original_cpu_ns": own_cpu, "pid": os.getpid(),
              "process_group": os.getpgrp(), "same_pid_exec_count": 1, "actual_pycache_prefix": sys.pycache_prefix,
              "provider_bootstrap_is_a_trusted_pre_entry_stage": True})
    attempt, original_checker_pass, sources_after = False, False, False
    qualification, candidate, protocol = evidence / "qualification", None, None
    report = {"schema": "hepta.mem.direct-quarter.cloud-qualification.v2", "status": "FAIL",
              "source_manifest_sha256": SOURCE_SHA, "build_result_sha256": BUILD_SHA,
              "library_sha256": LIBRARY_SHA, "object_sha256": OBJECT_SHA, "frame_review_sha256": FRAME_SHA,
              "original_application_runner_wall_seconds": 120,
              "original_native_child_wall_seconds": 30, "original_retained_checker_wall_seconds": 30, "wrapper_wall_seconds": WALL_SECONDS,
              "retained_qualification_logical_bytes_max": 8388608,
              "automatic_retry": False, "new_compiler_f0": 0, "new_core_generation": 0,
              "training_runs": 0, "model_calls": 0, "data_reads": 0}
    try:
        require(not STATIC_DRAFT_NOT_EXECUTABLE, "unbound static draft must not execute")
        require(all(type(v) is str and len(v) == 64 for v in
                    (BUILD_SHA, LIBRARY_SHA, OBJECT_SHA, FRAME_SHA, ADMISSION_SHA, CONTENT_SHA, INPUT_SHA)),
                "actual ELF/input identities are not yet bound")
        require(all(type(v) is int and v > 0 for v in
                    (LIBRARY_BYTES, INPUT_BYTES, INPUT_EXPANDED_BYTES, NATIVE_STACK_UPPER)),
                "actual artifact extents/stack are not yet bound")
        require(sys.flags.optimize == 0 and sys.platform == "linux" and platform.machine() == "x86_64",
                "unoptimized Linux x86_64 required")
        python = Path(sys.executable).resolve()
        python_identity = {"path": str(python), "bytes": python.stat().st_size, "sha256": digest(read(python, 33554432))}
        overrides = sorted(k for k in os.environ if k.startswith(("RUST", "CARGO_", "LD_", "DYLD_")) or
                           (k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH",
                                  "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONOPTIMIZE") and os.environ.get(k)))
        limits = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                  for name in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")}
        observation = {"python_executable": python_identity, "python": sys.version, "platform": platform.platform(),
                       "limits": limits, "affinity": sorted(os.sched_getaffinity(0)),
                       "nice": os.getpriority(os.PRIO_PROCESS, 0), "override_environment_keys_only": overrides,
                       "actual_wrapper_flags": dict(zip(_ENTRY_FLAG_NAMES, _ENTRY_FLAGS)),
                       "child_python_isolated_flag": True,
                       "limits_modified_by_wrapper": False, "aggregate_cgroup_claim": False}
        document(evidence / "TOOL_OBSERVATION.json", observation)
        require(set(overrides) <= {"PYTHONPATH"} and _ENTRY_FLAGS == (1, 1, 1, 1, 1, 0, 1)
                and limits["FSIZE"] == [4194304, 4194304] and limits["CORE"] == [0, 0],
                "loader overrides or CPU600 file/core profile differs")
        require(all(0 < x <= (16 << 30) for x in limits["AS"])
                and 0 < limits["CPU"][0] <= 550 and 0 < limits["CPU"][1] <= 560
                and all(32 <= x <= 64 for x in limits["NOFILE"]) and limits["STACK"][0] == 8388608
                and (limits["STACK"][1] == resource.RLIM_INFINITY or limits["STACK"][1] >= 8388608)
                and len(observation["affinity"]) == 1 and observation["nice"] >= 15,
                "inherited CPU600 resource profile differs")
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        require({p.name for p in inputs.iterdir()} == {INPUT_NAME, "ROOT_APPLICATION_SCOPE_GO_V2.json"},
                "exact two private originals")
        raw = read(inputs / INPUT_NAME)
        require(len(raw) == INPUT_BYTES and digest(raw) == INPUT_SHA, "private exact-byte input differs")
        original = evidence / "original_inputs"
        original.mkdir()
        put(original / INPUT_NAME, raw)
        go = read(inputs / "ROOT_APPLICATION_SCOPE_GO_V2.json", 16384)
        approval = json.loads(go)
        required = {"decision": "GO", "request_id": "cell-fcf2-mem-direct-quarter-qualification-v2",
                    "wrapper_sha256": digest(read(Path(__file__).resolve())),
                    "derive_child_go_from_actual_cloud_python_and_output": True,
                    "wrapper_same_pid_isolation_exec_count": 1, "qualification_child_only_omitted_environment_keys": ["PYTHONPATH"],
                    "parent_environment_unchanged": True,
                    "stage": "application_qualification", "source_manifest_sha256": SOURCE_SHA,
                    "build_result_sha256": BUILD_SHA, "library_sha256": LIBRARY_SHA,
                    "object_sha256": OBJECT_SHA, "frame_review_sha256": FRAME_SHA,
                    "artifact_admission_sha256": ADMISSION_SHA}
        require(all(approval.get(k) == v for k, v in required.items()), "root review identity differs")
        for name, value in {"compiler_f0_max": 0, "application_f0_exact": 33, "host_rejections_exact": 6,
                            "application_runner_wall_seconds": 120,
                            "qualification_child_wall_seconds": 30,
                            "retained_checker_wall_seconds": 30,
                            "retained_qualification_logical_bytes_max": 8388608,
                            "maximum_native_call_stack_bytes": NATIVE_STACK_UPPER}.items():
            require(type(approval.get(name)) is int and approval[name] == value, "root review scope differs")
        put(original / "ROOT_APPLICATION_SCOPE_GO_V2.json", go)
        report["root_scope_go_sha256"] = digest(go)
        bundle = evidence / "input"
        input_inventory = extract_input(raw, bundle)
        candidate = bundle / "candidate"
        before = source_guard(candidate)
        protocol = load(candidate / "PROTOCOL_V1.json")
        require(len(protocol["frozen_native_roster"]) == 33 and len(protocol["frozen_host_roster"]) == 6
                and protocol["whole_inner_seconds"] == 30
                and protocol["artifact_only_check_seconds"] == 30
                and protocol["whole_application_wrapper_seconds"] == 120
                and protocol["retained_logical_bytes"] == 8388608
                and protocol["original_file_limit"] == 450, "frozen protocol differs")
        library, build = bundle / "build/libmem_direct_quarter.so", bundle / "build/BUILD_RESULT.json"
        require(digest(read(library)) == LIBRARY_SHA and len(read(library)) == LIBRARY_BYTES
                and digest(read(build)) == BUILD_SHA
                and digest(read(bundle / "build/direct_quarter.o")) == OBJECT_SHA, "built artifact identity differs")
        elf = read(library)
        require(elf[:6] == b"\x7fELF\x02\x01" and int.from_bytes(elf[16:18], "little") == 3
                and int.from_bytes(elf[18:20], "little") == 62, "actual library ELF differs")
        frame_path = bundle / "review/FRAME_CHECK_V1.json"
        require(digest(read(frame_path)) == FRAME_SHA, "actual object frame review differs")
        frame = load(frame_path)
        require(frame["status"] == "PASS_READ_ONLY" and frame["library_sha256"] == LIBRARY_SHA
                and frame["object_sha256"] == OBJECT_SHA and frame["maximum_native_call_stack_bytes"] == NATIVE_STACK_UPPER
                and frame["object_library_text_equal"] is True, "actual frame/library binding differs")
        admission = bundle / "review/ELF_ADMISSION_V1.json"
        require(digest(read(admission)) == ADMISSION_SHA, "root actual ELF admission differs")
        a = load(admission)
        require(a["decision"] == "GO_STATIC_ACTUAL_ARTIFACT"
                and a["source_manifest_sha256"] == SOURCE_SHA and a["build_result_sha256"] == BUILD_SHA
                and a["library_sha256"] == LIBRARY_SHA and a["library_bytes"] == LIBRARY_BYTES
                and a["native_stack_upper_bytes"] == NATIVE_STACK_UPPER
                and 0 < NATIVE_STACK_UPPER < (8 << 20) and a["DT_NEEDED"] == [], "ELF admission binding")
        put(evidence / "CLOUD_WRAPPER.py", read(Path(__file__).resolve()))
        child_go_path = evidence / "DERIVED_APPLICATION_GO.json"
        child_go = {"schema": "hepta.mem.direct-quarter.application-go.v1", "decision": "GO",
                    "output_directory": str(qualification), "source_manifest_sha256": SOURCE_SHA,
                    "library_sha256": LIBRARY_SHA, "library_bytes": LIBRARY_BYTES,
                    "build_result_sha256": BUILD_SHA, "artifact_admission_sha256": ADMISSION_SHA,
                    "python_sha256": python_identity["sha256"], "native_calls": 33, "host_refusals": 6,
                    "maximum_wrapper_seconds": 120, "root_scope_sha256": digest(go),
                    "derivation_scope": "Only observed cloud Python and task-owned output path; fixed source/library/roster/cost unchanged."}
        document(child_go_path, child_go)
        cache_prefix = evidence / "empty-application-pycache-prefix"
        require(not cache_prefix.exists(), "fresh application import cache prefix")
        argv = [str(python), "-I", "-S", "-B", "-X", "pycache_prefix=" + str(cache_prefix),
                str(candidate / "source/run_direct_qualification.py"),
                "--source-manifest", str(candidate / "SOURCE_MANIFEST_V1.json"),
                "--source-manifest-sha256", SOURCE_SHA, "--library", str(library),
                "--library-sha256", LIBRARY_SHA, "--build-result", str(build),
                "--build-result-sha256", BUILD_SHA, "--artifact-admission", str(admission),
                "--artifact-admission-sha256", ADMISSION_SHA, "--execution-go", str(child_go_path),
                "--execution-go-sha256", digest(read(child_go_path)), "--output", str(qualification)]
        parent_env, child_env = qualification_environment(evidence)
        require(dict(os.environ) == parent_env, "parent environment changed before launch")
        attempt = True
        command(argv, evidence, "QUALIFICATION", COMMAND_SECONDS, deadline, child_env)
        require(dict(os.environ) == parent_env, "parent environment changed after child")
        completed = load(qualification / "EXECUTION_RESULT.json")
        require(completed["status"] == "PASS" and completed["source_intact"] is True
                and completed["call_count"] == {"begin": 33, "confirmed_return": 33,
                                                "total_call_interval": [33, 33]},
                "original application runner did not pass")
        science_inventory = inventory(qualification, 450, 8388608, 2097152)
        checked = load(qualification / "ARTIFACT_CHECK.json")
        require(checked["status"] == "PASS" and checked["native"] == 33
                and checked["native_success"] == 10 and checked["native_refusal"] == 23
                and checked["host_refusal"] == 6 and checked["native_unknown_intervals"] == 0
                and completed["artifact_check_sha256"] == digest(read(qualification / "ARTIFACT_CHECK.json")),
                "original one artifact-only checker did not pass")
        original_checker_pass = True
        require(source_guard(candidate) == before, "scientific source changed")
        for row in input_inventory:
            require(digest(read(bundle / row["path"])) == row["sha256"], "copied input changed")
        require(digest(read(python, 33554432)) == python_identity["sha256"]
                and read(inputs / INPUT_NAME) == raw
                and read(inputs / "ROOT_APPLICATION_SCOPE_GO_V2.json", 16384) == go, "tool/private input changed")
        report.update(status="PASS", original_artifact_check_sha256=digest(read(qualification / "ARTIFACT_CHECK.json")),
                      qualification_files=len(science_inventory),
                      qualification_logical_bytes=sum(x["bytes"] for x in science_inventory))
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        if candidate is not None:
            try:
                source_guard(candidate)
                sources_after = True
            except BaseException:
                report["status"] = "FAIL"
                report["final_source_error"] = traceback.format_exc()
        counts = {"recorded_intents": 0, "verified_return_records": 0, "observed_unpaired_intents": 0}
        try:
            if protocol is not None:
                counts = observed_calls(qualification, protocol)
            inventory(qualification, 450, 8388608, 2097152)
        except BaseException:
            report["status"] = "FAIL"
            report["partial_observation_error"] = traceback.format_exc()
        confirmed = counts["verified_return_records"]
        interval = [confirmed, 33 if sources_after else None] if attempt else [0, 0]
        if original_checker_pass and report["status"] == "PASS" and confirmed == 33:
            interval = [33, 33]
        children1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        report.update(observed_calls=counts, application_f0_call_interval=interval,
                      qualification_parent_launch_attempted=attempt, source_guard_after=sources_after,
                      abnormal_descendant_quiescence_claimed=False,
                      unknown_scope="Non-success after launch uses the full remaining frozen call ceiling, not absent markers as zero.",
                      wall_ns_before_archive=time.perf_counter_ns() - started,
                      coordinator_cpu_ns_before_archive=time.process_time_ns() - own_cpu,
                      waited_children_cpu_seconds=children1.ru_utime + children1.ru_stime - children0.ru_utime - children0.ru_stime,
                      coordinator_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      child_max_individual_peak_rss_bytes=children1.ru_maxrss * 1024,
                      rss_scope="separate process peaks; not exact simultaneous process-tree peak",
                      cost_scope="Counters label their observation points; archive fields extend timing. Final process costs require provider termination.")
        document(evidence / "WRAPPER_RESULT_BEFORE_ARCHIVE.json", report)
        try:
            archive = package(evidence, work)
            document(work / "MEM_DIRECT_QUARTER_QUAL_ARCHIVE.json", archive)
            report["archive"] = {k: archive[k] for k in ("bytes", "sha256", "parts")}
        except BaseException:
            report["status"] = "FAIL"
            report["packaging_error"] = traceback.format_exc()
        report["wall_ns_through_archive"] = time.perf_counter_ns() - started
        report["coordinator_cpu_ns_through_archive"] = time.process_time_ns() - own_cpu
        if time.perf_counter_ns() >= deadline:
            report["status"] = "FAIL"
            report["deadline_error"] = "original wrapper deadline exceeded"
        document(work / "MEM_DIRECT_QUARTER_QUAL_RESULT.json", report)
        observed = time.perf_counter_ns()
        terminal = {"status": "PASS" if report["status"] == "PASS" and observed < deadline else "FAIL",
                    "original_deadline_ns": deadline, "observed_monotonic_ns": observed,
                    "result_sha256": digest(read(work / "MEM_DIRECT_QUARTER_QUAL_RESULT.json")),
                    "scope": "single post-result sample; final receipt write/print/exit require authoritative cloud termination"}
        document(work / "MEM_DIRECT_QUARTER_QUAL_TERMINAL.json", terminal)
        print(json.dumps({"status": terminal["status"], "application_f0_call_interval": interval,
                          "new_compiler_f0": 0, "result_sha256": terminal["result_sha256"]}), flush=True)
    return 0 if terminal["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
