"""Finite metadata-only execution wrapper. Imports occur only after exact root GO."""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import stat
import struct
import sys
import time
import traceback

SOURCE_SHA = "c9f9a9203ca03f52167c224987823992b84d4d281ab29a4bc1ff22332433a5c6"
CASE_IDS = {
 "rog_profile3": ["profile_current_b2", "profile_parent_v9_rejected", "profile_adapter_mismatch_rejected"],
 "pocket_capacity5": ["capacity_context_actual_train", "capacity_context_actual_owned",
                     "capacity_context_wrong_q_pin", "capacity_context_wrong_binary", "capacity_context_wrong_source"],
}
MAX_NS = 60_000_000_000
MAX_OUTPUT = 8 * 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read(path, cap=1048576):
    p = pathlib.Path(path)
    require(p.is_absolute() and ".." not in p.parts, "absolute regular original path")
    require(all(not x.is_symlink() for x in (p, *p.parents)), "no symbolic original")
    with p.open("rb") as f:
        a = os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap, "bounded regular original")
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    require(len(raw) == a.st_size and (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns)
            == (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns), "stable original read")
    return raw

def pin(path, raw=None):
    raw = read(path) if raw is None else raw
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def checked(record, cap=1048576):
    require(type(record) is dict and set(record) == {"path", "bytes", "sha256"}, "exact FilePin")
    raw = read(record["path"], cap)
    require(pin(record["path"], raw) == record, "exact original bytes and SHA")
    return raw

def decode(raw):
    def unique(items):
        v = {}
        for k, x in items:
            require(k not in v, "duplicate JSON key")
            v[k] = x
        return v
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= 2 * 1048576, "bounded metadata output")
    path = pathlib.Path(path)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(path, raw)

def retention(root):
    total = 0
    for path in root.rglob("*"):
        st = path.lstat()
        require(not stat.S_ISLNK(st.st_mode), "no output symlink")
        if stat.S_ISREG(st.st_mode):
            require(st.st_nlink == 1, "independent output")
            total += st.st_size
        else:
            require(stat.S_ISDIR(st.st_mode), "no output special file")
    require(total <= MAX_OUTPUT, "metadata logical output bound")
    return total

def full_guard(inputs):
    raw = checked(inputs["source_manifest"])
    require(inputs["source_manifest"]["sha256"] == SOURCE_SHA, "same frozen V3 source")
    manifest = decode(raw)
    require(len(manifest["files"]) == 88, "all eighty-eight frozen members")
    root = pathlib.Path(inputs["source_root"])
    seen = set()
    for row in manifest["files"]:
        rel = pathlib.PurePosixPath(row["path"])
        require(not rel.is_absolute() and ".." not in rel.parts and str(rel) not in seen, "unique source member")
        seen.add(str(rel))
        checked({"path": str(root / rel), "bytes": row["bytes"], "sha256": row["sha256"]})
    for row in inputs["original_metadata_guards"]:
        checked(row)
    return {"source_manifest": inputs["source_manifest"], "source_members": len(seen),
            "original_metadata_files": len(inputs["original_metadata_guards"]),
            "source_mutations": 0, "original_mutations": 0}

def actual_environment():
    lines = pathlib.Path("/proc/self/cgroup").read_text().splitlines()
    cg = [x[3:] for x in lines if x.startswith("0::")]
    require(len(cg) == 1 and cg[0].startswith("/"), "actual cgroup v2")
    root = pathlib.Path("/sys/fs/cgroup") / cg[0].lstrip("/")
    memory = (root / "memory.max").read_text().strip()
    cpu = (root / "cpu.max").read_text().strip().split()
    require(memory == "536870912" and cpu == ["100000", "100000"], "frozen 512MiB and one CPU")
    return {"pid": os.getpid(), "ppid": os.getppid(), "cgroup": cg[0],
            "cgroup_pids": sorted(map(int, (root / "cgroup.procs").read_text().split())),
            "memory_max_bytes": int(memory), "cpu_max": list(map(int, cpu)),
            "python": sys.version, "clock_id": "CLOCK_MONOTONIC|"
                + pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
                + "|" + os.readlink("/proc/self/ns/time")}

class Recorder:
    def __init__(self, output, start):
        self.output, self.start, self.deadline = output, start, start + MAX_NS
        self.events, self.completed = [], []
        self.current_case = None
    def check(self):
        require(time.monotonic_ns() < self.deadline, "same original sixty-second deadline")
        retention(self.output)
    def call(self, case_root, name, arguments, operation, expected_error=None):
        self.check()
        directory = case_root / name
        directory.mkdir()
        write(directory / "INPUT.json", arguments)
        begun = {"schema": "hepta.research.b2-identity-call-begin.v3", "name": name,
                 "case": self.current_case, "attempt": 1, "started_ns": time.monotonic_ns(),
                 "original_deadline_ns": self.deadline, "expected_error": expected_error}
        write(directory / "BEGIN.json", begun)
        try:
            value = operation()
        except Exception as error:
            returned = {"kind": "EXCEPTION", "type": type(error).__name__, "message": str(error),
                        "traceback": traceback.format_exc(), "ended_ns": time.monotonic_ns()}
            returned_pin = write(directory / "OUTCOME.json", returned)
            self.events.append({"case": self.current_case, "name": name, "outcome": returned_pin})
            require(type(error) is ValueError and expected_error is not None and str(error) == expected_error,
                    "exact expected semantic ValueError, not an incidental failure")
            self.check()
            return None
        returned_pin = write(directory / "OUTCOME.json",
                             {"kind": "RETURN", "value": value, "ended_ns": time.monotonic_ns()})
        self.events.append({"case": self.current_case, "name": name, "outcome": returned_pin})
        require(expected_error is None, "expected refusal did not occur")
        self.check()
        return value

def restrict_io(inputs, root, output, sources):
    allowed = {str(root / x) for x in ("METADATA_INPUTS_V3.json", "ROOT_SCOPE_GO_V3.json",
               "STAGE_RUNTIME_MANIFEST_V3.json", "metadata_runtime.py", "identity_cases.py",
               "run_rog_profile3.py", "run_pocket_capacity5.py")}
    allowed |= {inputs["source_manifest"]["path"], inputs["python"]["path"]}
    allowed |= {x["path"] for x in inputs["original_metadata_guards"]}
    allowed |= {str(pathlib.Path(inputs["source_root"]) / x["path"]) for x in sources}
    allowed |= {inputs["source_archive"]["path"]}
    reads = set()
    # A pinned .py must be loaded from its checked source bytes, never an unpinned cache.
    source_cache_paths = {importlib.util.cache_from_source(p, optimization="")
                          for p in allowed if p.endswith(".py")}
    output_prefix = str(output) + "/"
    stdlib_prefix = str(pathlib.Path(os.__file__).parent) + "/"
    def audit(event, args):
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "ctypes.dlopen",
                     "socket.connect", "socket.bind"):
            raise PermissionError("metadata runner cannot dispatch or invoke a model/native process")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = os.fsdecode(args[0])
            if not pathlib.Path(path).is_absolute():
                path = str(pathlib.Path.cwd() / path)
            if path in source_cache_paths:
                mode, flags = args[1], args[2]
                writing_cache = isinstance(mode, str) and any(x in mode for x in ("w", "a", "x", "+"))
                writing_cache = writing_cache or isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
                if writing_cache:
                    raise PermissionError("pinned-source cache writes are forbidden")
                raise FileNotFoundError(2, "force checked source load; no bytecode cache is consumed", path)
            in_output = path.startswith(output_prefix)
            require(path in allowed or in_output or path.startswith(stdlib_prefix),
                    "metadata read outside exact originals/source/stdlib/output allowlist: " + path)
            mode, flags = args[1], args[2]
            writing = isinstance(mode, str) and any(x in mode for x in ("w", "a", "x", "+"))
            writing = writing or isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
            require(not writing or in_output, "all originals/source are read-only")
            if not writing:
                reads.add(path)
    sys.addaudithook(audit)
    return reads

def main(stage, original_started_ns):
    root = pathlib.Path(__file__).resolve().parent
    require(sys.argv[1:2] == ["--scope-go-sha256"] and len(sys.argv) == 3, "exact frozen argv")
    require(__debug__ and not sys.flags.optimize, "optimization disabled")
    go_raw = read(root / "ROOT_SCOPE_GO_V3.json")
    require(hashlib.sha256(go_raw).hexdigest() == sys.argv[2], "exact actual root GO bytes")
    go = decode(go_raw)
    require(go["schema"] == "hepta.research.b2-v3-identity-root-scope-go.v1"
            and go["status"] == "GO" and go["scope_id"] == "fcf2-b2-v3-eight-metadata-20261223"
            and go["formal_study_authorized"] is False and go["new_Reader_calls"] == go["new_native_calls"] == 0
            and go["stage_order"] == ["rog_profile3", "pocket_capacity5"]
            and go["cumulative_internal_reservation_ns"] == 2 * MAX_NS, "one explicit split-stage scope")
    bound = go["stages"][stage]
    require(bound["stage"] == stage and bound["case_ids"] == CASE_IDS[stage], "fixed original roster slice")
    inputs = decode(checked(bound["inputs"]))
    require(bound["inputs"]["path"] == str(root / "METADATA_INPUTS_V3.json")
            and inputs["stage"] == stage and inputs["case_ids"] == CASE_IDS[stage], "actual local frozen inputs")
    runtime = decode(checked(bound["runtime_manifest"]))
    require(runtime["stage"] == stage and runtime["inputs"] == bound["inputs"]
            and runtime["source_manifest"] == inputs["source_manifest"], "same runtime/input/source")
    for row in runtime["files"]:
        checked(row)
    python_path = pathlib.Path(sys.executable).resolve()
    require(str(python_path) == inputs["python"]["path"], "actual fixed Python path")
    checked(inputs["python"], 16 * 1048576)
    output = pathlib.Path(inputs["output_directory"])
    output.mkdir()
    recorder = Recorder(output, original_started_ns)
    error, guards_before, guards_after, environment, reads = None, None, None, None, set()
    try:
        environment = actual_environment()
        write(output / "BEGIN.json", {"schema": "hepta.research.b2-identity-stage-begin.v3",
            "stage": stage, "case_ids": CASE_IDS[stage], "started_ns": original_started_ns,
            "original_deadline_ns": recorder.deadline, "root_go": pin(root / "ROOT_SCOPE_GO_V3.json", go_raw),
            "input": bound["inputs"], "runtime_manifest": bound["runtime_manifest"],
            "actual_environment": environment, "attempts": 1})
        recorder.check()
        guards_before = full_guard(inputs)
        sources = decode(checked(inputs["source_manifest"]))["files"]
        reads = restrict_io(inputs, root, output, sources)
        sys.path.insert(0, str(pathlib.Path(inputs["source_root"]) / "source"))
        require(not any(x in sys.modules for x in ("bindings", "raw_projection", "profile_artifacts")), "fresh module namespace")
        import identity_cases
        results = identity_cases.run(stage, inputs, recorder)
        require([x["case"] for x in results] == CASE_IDS[stage], "all and only fixed stage cases")
        guards_after = full_guard(inputs)
        require(guards_after == guards_before, "unchanged complete source and original frontier")
        recorder.check()
    except BaseException:
        error = traceback.format_exc()
    result = {"schema": "hepta.research.b2-identity-stage-result.v3", "stage": stage,
        "status": "PASS" if error is None else "FAIL", "error": error,
        "original_started_ns": original_started_ns, "original_deadline_ns": recorder.deadline,
        "completed_cases": recorder.completed, "actual_top_level_calls": recorder.events,
        "case_count": len(recorder.completed), "source_before": guards_before, "source_after": guards_after,
        "new_Reader_calls": 0, "new_native_calls": 0, "official_feature_label_payload_reads": 0,
        "old_qualifications_reexecuted": False, "artificial_profile_relabelled": False,
        "actual_read_paths_after_admission": sorted(reads), "formal_study_authorized": False}
    rp = write(output / "RESULT.json", result)
    end = time.monotonic_ns()
    tp = write(output / "TERMINAL.json", {"schema": "hepta.research.b2-identity-stage-terminal.v3",
        "status": "PASS" if error is None and end < recorder.deadline else "FAIL",
        "result": rp, "after_result_write_ns": end, "original_started_ns": original_started_ns,
        "original_deadline_ns": recorder.deadline, "new_Reader_calls": 0, "new_native_calls": 0})
    logical = retention(output)
    observed_end = time.monotonic_ns()
    okay = error is None and observed_end < recorder.deadline
    write(output / "OBSERVED.json", {"schema": "hepta.research.b2-identity-stage-observed.v3",
        "status": "PASS" if okay else "FAIL", "stage": stage, "result": rp, "terminal": tp,
        "clock_id": None if environment is None else environment["clock_id"],
        "original_started_ns": original_started_ns, "actual_end_ns": observed_end,
        "observed_elapsed_ns": observed_end-original_started_ns,
        "original_deadline_ns": recorder.deadline, "logical_bytes_before_this_record": logical,
        "final_instrumentation_write_unmeasured": True, "h_authoritative_exit_zero_also_required": True})
    if time.monotonic_ns() >= recorder.deadline:
        write(output / "AFTER_OBSERVED_DEADLINE_FAIL.json", {"status": "FAIL", "same_deadline": recorder.deadline})
        return 1
    return 0 if okay else 1
