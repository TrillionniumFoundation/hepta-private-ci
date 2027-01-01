"""Identity and durable output helpers; no model imports or execution."""
from __future__ import annotations
import hashlib, json, os, pathlib, stat, sys
ROOT_SCHEMA = "hepta.weightcode.scan.exposure-config.v1"
INPUT_SCHEMA = "hepta.weightcode.scan.factorial-input-freeze.v1"
SOURCE_SCHEMA = "hepta.weightcode.scan.exposure-source-freeze.v1"
REVIEW_SCHEMA = "hepta.weightcode.scan.exposure-source-review.v1"
PROGRAM_SHA = "b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320"
CHILD_SHA = "6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0"
TEST_SHA = "32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a"
SOURCE_COMMIT = "401fe225f9553156a6f34bfa723dc965ee33a096"
HF_REVISION = "4c27541829737b8a4c438634d12792043409706d"
FORWARD_SHA = "ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0"
PARENT_SHA = "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
EXPERIENCE_SHA = "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255"
SUCCESS_S, HARD_S, PROVIDER_S, CPU_S = 600.0, 604.0, 605, 2400.0
MEMORY_CHOICES, PROGRAM_AS = (2 * 1024**3, 4 * 1024**3), 8 * 1024**3
MAX_LOG, MAX_OUTPUT = 1024**2, 64 * 1024**2

def need(value, message):
    if not value:
        raise RuntimeError(message)

def file_desc(path):
    p = pathlib.Path(path)
    need(p.is_absolute(), "absolute file path required")
    st = p.lstat()
    need(stat.S_ISREG(st.st_mode) and not p.is_symlink(), "regular file required: " + str(p))
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024**2), b""):
            h.update(b)
    st2 = p.stat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
         (st2.st_dev, st2.st_ino, st2.st_size, st2.st_mtime_ns), "file changed during read")
    return {"path": str(p), "bytes": st.st_size, "sha256": h.hexdigest()}

def check_desc(d):
    need(isinstance(d, dict) and {"path","bytes","sha256"} <= set(d), "bad descriptor")
    actual = file_desc(d["path"])
    need(type(d["bytes"]) is int and actual["bytes"] == d["bytes"] and
         actual["sha256"] == d["sha256"], "descriptor mismatch: " + str(d["path"]))
    return actual

def read_bound(d, maximum=4*1024**2):
    check_desc(d)
    need(d["bytes"] <= maximum, "JSON size cap")
    raw = pathlib.Path(d["path"]).read_bytes()
    need(len(raw) == d["bytes"] and hashlib.sha256(raw).hexdigest() == d["sha256"],
         "JSON changed between identity and parse")
    return json.loads(raw)

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def create_json(path, obj):
    path = pathlib.Path(path)
    raw = (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    finally:
        os.close(fd)
    fsync_dir(path.parent)
    actual = file_desc(path)
    need(actual["bytes"] == len(raw) and actual["sha256"] == hashlib.sha256(raw).hexdigest(),
         "output readback mismatch")
    return actual

def json_event(handle, obj):
    handle.write(json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n")
    handle.flush()
    os.fsync(handle.fileno())

def source_verify(desc):
    f = read_bound(desc)
    need(f.get("schema") == SOURCE_SCHEMA, "source freeze schema")
    rows = f["files"]
    names = [x["relative_path"] for x in rows]
    need(len(names) == len(set(names)), "duplicate source file")
    root = pathlib.Path(desc["path"]).parent
    for item in rows:
        name = pathlib.PurePosixPath(item["relative_path"])
        need(not name.is_absolute() and ".." not in name.parts, "unsafe source relative path")
        check_desc({"path": str(root.joinpath(*name.parts)), "bytes": item["bytes"],
                    "sha256": item["sha256"]})
    return f

def verify_inputs(desc):
    f = read_bound(desc, 8*1024**2)
    need(f.get("schema") == INPUT_SCHEMA, "input freeze schema")
    need(f.get("official_source_commit") == SOURCE_COMMIT and
         f.get("hf_revision") == HF_REVISION, "upstream version mismatch")
    rows = f["files"]
    roles, paths = [x["role"] for x in rows], [x["path"] for x in rows]
    need(len(roles) == len(set(roles)) and len(paths) == len(set(paths)), "duplicate input")
    actual = [check_desc(x) for x in rows]
    return f, {x["role"]: x for x in rows}, actual

def config_load(path, digest):
    d = file_desc(path)
    need(d["sha256"] == digest, "config hash mismatch")
    c = read_bound(d)
    need(c.get("schema") == ROOT_SCHEMA and c.get("execution_admitted") is True,
         "configuration is not admitted")
    need(c.get("single_dispatch_authority") == "root" and
         isinstance(c.get("science_key"), str) and 8 <= len(c["science_key"]) <= 128 and
         isinstance(c.get("execution_id"), str) and 8 <= len(c["execution_id"]) <= 128,
         "root one-shot identity absent")
    memory_max = c.get("resources", {}).get("physical_memory_max_bytes")
    need(type(memory_max) is int and memory_max in MEMORY_CHOICES, "root must preselect 2GiB or 4GiB")
    need(c.get("resources") == {"success_wall_s": 600, "hard_wall_s": 604,
         "provider_wall_s": 605, "aggregate_cgroup_cpu_s": 2400,
         "cpu_quota_cores": 4, "physical_memory_max_bytes": memory_max,
         "program_address_space_bytes": PROGRAM_AS, "numpy_threads": 4,
         "worker_cpu_soft_hard_s": [2400, 2401], "supervisor_cpu_soft_hard_s": [20, 21]},
         "resource contract differs")
    source_verify(c["source_freeze"])
    review = read_bound(c["final_review"])
    need(review.get("schema") == REVIEW_SCHEMA and review.get("review_pass") is True and
         review.get("scientific_execution_admitted") is True, "final review absent or false")
    for name in ("source_freeze", "input_freeze"):
        need(review.get(name + "_sha256") == c[name]["sha256"], "review binding: " + name)
    need(review.get("program_sha256") == PROGRAM_SHA and
         review.get("forward_sha256") == c["forward_sha256"], "review program/forward mismatch")
    contract = review.get("program_behavior", {})
    required = {"teacher_old_grammar_rows": 13203, "teacher_jump_grammar_rows": 964,
                "official_supervised_rows": 65, "combined_fit_rows": 14232,
                "adam_trajectories": 2, "adam_snapshots": 8,
                "numpy_forward_calls": 55, "numpy_forward_rows": 49912,
                "gradient_steps": 600, "optimizer_steps": 600,
                "mutable_coordinates": 257, "minibatch_rows": 65,
                "test_selected_winners": 0, "new_LLM_calls": 0}
    for name, value in required.items():
        need(type(contract.get(name)) is int and contract[name] == value,
             "unclosed program behavior: " + name)
    need(c["forward_sha256"] == FORWARD_SHA and c["parent_canonical_sha256"] == PARENT_SHA,
         "fixed published base/forward mismatch")
    need(review.get("execution_id") == c["execution_id"] and
         review.get("science_key") == c["science_key"], "review one-shot identity mismatch")
    need(review.get("forward_import_has_no_model_calls") is True, "forward import not qualified")
    need(review.get("resources") == c["resources"], "review resource profile mismatch")
    preparation_costs(c["preparation_costs"])
    return c, d, review

def runtime_verify(c):
    need(sys.version == c["python_version"], "Python version mismatch")
    need(os.path.abspath(sys.executable) == c["python_executable"], "Python entry path mismatch")
    check_desc(c["python_binary"])
    need(str(pathlib.Path(sys.executable).resolve()) == c["python_binary"]["path"],
         "Python resolved binary mismatch")
    need(sys.platform == "linux" and sys.byteorder == "little", "Linux little-endian required")

def preparation_costs(desc):
    """Validate reported intervals without inventing an end-to-end preparation cost."""
    r = read_bound(desc)
    need(type(r) is dict and set(r) == {
        "schema", "coverage", "cost_ledger_closed", "end_to_end_total",
        "entries", "unmeasured"}, "cost ledger v2 key set")
    need(r["schema"] == "hepta.weightcode.scan.preparation-costs.v2" and
         r["coverage"] == "reported_measurements_only" and
         r["cost_ledger_closed"] is False and r["end_to_end_total"] is None,
         "preparation coverage must remain partial, without an end-to-end total")
    need(type(r["entries"]) is list and 1 <= len(r["entries"]) <= 128 and
         type(r["unmeasured"]) is list and 1 <= len(r["unmeasured"]) <= 128,
         "reported and unmeasured preparation intervals required")
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"
    def token(value):
        return type(value) is str and 1 <= len(value) <= 128 and all(
            ch in alphabet for ch in value)
    missing = set()
    for item in r["unmeasured"]:
        need(type(item) is dict and set(item) == {"phase", "interval", "reason"} and
             token(item["phase"]) and item["interval"] in {
                 "after_reported_prefix_to_phase_end", "outside_reported_intervals",
                 "complete_preparation_workflow"} and item["reason"] in {
                 "not_reported", "not_measured", "partial_timer_excludes_tail",
                 "overlap_or_gaps_not_resolved"}, "unmeasured preparation interval")
        key = (item["phase"], item["interval"])
        need(key not in missing, "duplicate unmeasured interval")
        missing.add(key)
    need(any(interval == "complete_preparation_workflow" for _, interval in missing),
         "complete preparation workflow is not measured")
    seen = set()
    for e in r["entries"]:
        need(type(e) is dict and set(e) == {
            "phase", "elapsed_s", "elapsed_kind", "measurement_start", "measurement_end",
            "source_bytes", "source_sha256", "source_elapsed_field", "basis"},
            "cost row must be an explicit safe projection without tool capabilities")
        need(token(e["phase"]) and token(e["source_elapsed_field"]) and
             e["basis"] in {"producer_reported_measurement", "external_tool_reported_interval"} and
             e["measurement_start"] in {
                 "producer_timer_start", "external_request_start", "named_phase_start"},
             "cost measurement identity and start boundary")
        need(type(e["elapsed_s"]) in (int, float) and
             0 <= e["elapsed_s"] < float("inf") and type(e["source_bytes"]) is int and
             e["source_bytes"] > 0 and type(e["source_sha256"]) is str and
             len(e["source_sha256"]) == 64 and
             all(ch in "0123456789abcdef" for ch in e["source_sha256"]),
             "invalid reported preparation measurement")
        if e["elapsed_kind"] == "prefix":
            need(e["measurement_end"] in {
                     "before_final_fsync", "before_phase_end", "last_reported_progress"} and
                 (e["phase"], "after_reported_prefix_to_phase_end") in missing,
                 "prefix must retain an explicitly unmeasured tail")
        elif e["elapsed_kind"] == "full_interval":
            need(e["measurement_end"] in {"after_final_fsync", "external_process_return"} and
                 "before" not in e["source_elapsed_field"].lower(),
                 "full interval cannot use a pre-terminal or pre-fsync source field")
        else:
            need(False, "elapsed_kind must be prefix or full_interval")
        key = (e["phase"], e["source_sha256"], e["source_elapsed_field"])
        need(key not in seen, "duplicate reported measurement")
        seen.add(key)
    # Measurements may overlap or leave gaps. Do not sum them into a workflow total.
    return r
