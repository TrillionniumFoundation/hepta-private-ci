"""New CPU600 child origin diagnosis only; no source-file/module-body reads."""
import sys
ENTRY_MODULE_NAMES = tuple(sys.modules)
ENTRY_DONT_WRITE_BYTECODE = sys.dont_write_bytecode
sys.dont_write_bytecode = True
import time
START = time.monotonic()
CPU_START = time.process_time()
# Same fixed stdlib import family as the earlier application bootstrap.
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import traceback
import warnings
import zlib

BOOT = json.loads("{\"schema\":\"hepta.loaded-origin-probe-bootstrap.v1\",\"task_id\":\"ndu-colab-loaded-origin-cpu600-282018-v1\",\"account_alias\":\"qiqian\",\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"provision_key\":\"hc-06e549192a4c00ca4cd96a15ab2391a7ededec2d\",\"remote_root\":\"/content/hepta_jobs\",\"input_name\":\"probe.json\",\"input_pin\":{\"bytes\":195,\"sha256\":\"d497155df81154970168846625fef3a8517b8f87c94be08dee8405e5039cd294\"},\"manifest_pin\":{\"bytes\":434,\"sha256\":\"9130d9a7802be228b8048b7ad9a9b3c86f9d913061e496b82497c644f2d51ffd\"},\"process_profile\":{\"name\":\"private-cpu-process-600-as16g-v1\",\"wall_seconds\":600,\"cpu_soft_seconds\":550,\"cpu_hard_seconds\":560,\"address_space_bytes\":17179869184,\"file_bytes\":4194304,\"nofile\":64,\"core_bytes\":0,\"nice\":15,\"affinity_count\":1,\"scope\":\"scientific-child-process\",\"cgroup_enforced\":false,\"aggregate_memory_or_CPU_quota_claimed\":false},\"original_rule_pin\":{\"bytes\":291,\"sha256\":\"bba75df9b180f45302afdec17d1be0cd61b47d1aaee561c325f0827ca4888ec4\"},\"original_runtime_source_pin\":{\"bytes\":5524,\"sha256\":\"dacda84005c524a5542cd5c22744592dbb6939c995986ac11d35e7c95f3824e8\"},\"private_protocol_sha256\":\"1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9\",\"future_endpoint\":null,\"future_kernel_id\":null,\"future_router_intent\":null}")
IO = {"read_paths": [], "write_paths": [], "opens": 0, "closes": 0,
      "read_bytes": 0, "written_bytes": 0}
RECORD = {"schema": "hepta.colab-new-child-loaded-origin-diagnostic.v1",
          "complete": False, "first_error": None, "late_errors": [],
          "new_child_observation_only": True, "old_v3_offender_reproduction_claimed": False,
          "original_rule_changed": False, "full_runtime_snapshot_performed": False,
          "runtime_admitted": False, "loaded_module_contents_read": 0,
          "rejected_path_contents_read": 0, "model_calls": 0, "fit_calls": 0,
          "teacher_calls": 0, "flow_calls": 0, "explicit_compile_calls": 0,
          "scientific_module_imports_requested_by_probe": 0, "observed_modules": []}
WORK = None
OWNED_OUTPUT = False
READ_ALLOWED = set()
FINAL = False


def need(value, rule):
    if not value:
        raise ValueError(rule)


def tick():
    need(time.monotonic() - START <= (30 if FINAL else 20)
         and time.process_time() - CPU_START <= 15,
         "fixed new-child diagnostic work bound")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def metadata(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
            str(value.st_mtime_ns), str(value.st_ctime_ns)]


def read_owned(path, cap):
    tick()
    path = Path(path)
    need(str(path) in READ_ALLOWED and path.resolve(strict=True) == path,
         "only four explicit task-owned readable files")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    IO["opens"] += 1
    IO["read_paths"].append(str(path))
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded task-owned regular file")
        raw = b""
        while True:
            tick()
            part = os.read(fd, min(65536, cap - len(raw) + 1))
            raw += part
            IO["read_bytes"] += len(part)
            need(len(raw) <= cap and IO["read_bytes"] <= 1 << 20, "diagnostic read cap")
            if not part:
                break
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        need(metadata(before) == metadata(after) == metadata(named)
             and len(raw) == before.st_size, "complete stable task-owned read")
        return raw, {"pin": pin(raw), "metadata": metadata(after)}
    finally:
        os.close(fd)
        IO["closes"] += 1


def allowed(path, source, script):
    return (path == script or path == source or source in path.parents
            or str(path).startswith(("/usr/","/lib/","/lib64/"))
            or path == Path(sys.base_prefix).resolve()
            or Path(sys.base_prefix).resolve() in path.parents)

def text_field(value):
    need(value is None or type(value) is str and len(value) <= 4096,
         "bounded diagnostic metadata string")
    return value


def classify_path(value, source, script, cached=False):
    result = {"value": value if type(value) is str and len(value) <= 4096 else None,
              "value_type": type(value).__name__,
              "value_length": len(value) if type(value) is str else None,
              "resolved": None, "allowed_by_original_rule": None,
              "is_regular_file": None, "failure": None}
    if type(value) is not str or len(value) > 4096 or not Path(value).is_absolute():
        result["failure"] = "bounded absolute cache path" if cached else "bounded absolute module path"
        return result
    try:
        path = Path(value)
        if cached and not path.exists():
            result["cache_exists"] = False
            return result
        if cached:
            result["cache_exists"] = True
        actual = path.resolve(strict=True)
        result["resolved"] = str(actual)
        result["allowed_by_original_rule"] = allowed(actual, source, script)
        # Preserve the original short circuit: do not even stat the rejected target.
        if result["allowed_by_original_rule"]:
            result["is_regular_file"] = actual.is_file()
        if not result["allowed_by_original_rule"] or not result["is_regular_file"]:
            result["failure"] = "loaded existing cache origin" if cached else "loaded source origin"
    except BaseException as exc:
        result["failure"] = "path resolution exception"
        result["exception"] = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    return result


def observe(source, script):
    modules = list(sys.modules.items())
    names = [name for name, _ in modules]
    forbidden = ("numpy", "onnxruntime", "tokenizers", "torch", "tensorflow")
    bad_imports = [name for name in names if any(name == x or name.startswith(x + ".")
                                               for x in forbidden)]
    RECORD.update(module_count=len(modules), forbidden_imports=bad_imports,
                  entry_module_names=list(ENTRY_MODULE_NAMES),
                  newly_imported_names=sorted(set(names) - set(ENTRY_MODULE_NAMES)),
                  original_first_failure=None, module_origin_failures=[],
                  checked_source=str(source), checked_script=str(script),
                  original_rule_pin=BOOT["original_rule_pin"],
                  original_runtime_source_pin=BOOT["original_runtime_source_pin"])
    if bad_imports:
        RECORD["original_first_failure"] = {"stage": "forbidden_imports",
            "rule": "no model or array package imported in this stdlib child", "names": bad_imports}
    if len(modules) > 512:
        RECORD["original_first_failure"] = RECORD["original_first_failure"] or {
            "stage": "module_count", "rule": "bounded loaded module count"}
        raise ValueError("original 512-module cap; no unbounded scan")
    for index, (name, module) in enumerate(modules):
        tick()
        need(type(name) is str and len(name) <= 1024, "bounded module name")
        RECORD["current_module"] = {"order": index, "name": name}
        row = {"order": index, "name": name, "origin": None, "file": None,
               "cached": None, "failures": []}
        if module is not None:
            spec = getattr(module, "__spec__", None)
            origin = getattr(spec, "origin", None)
            filename = getattr(module, "__file__", None)
            cached = getattr(module, "__cached__", None)
            if origin is not None and type(origin) is not str:
                row["origin_type"] = type(origin).__name__
                row["failures"].append("module origin type")
            else:
                row["origin"] = text_field(origin)
            row["file"] = text_field(filename) if filename is None or type(filename) is str else None
            if filename is not None:
                row["file_check"] = classify_path(filename, source, script)
                if row["file_check"]["failure"]:
                    row["failures"].append(row["file_check"]["failure"])
            row["cached"] = text_field(cached) if cached is None or type(cached) is str else None
            if cached is not None:
                row["cache_check"] = classify_path(cached, source, script, cached=True)
                if row["cache_check"]["failure"]:
                    row["failures"].append(row["cache_check"]["failure"])
        RECORD["observed_modules"].append(row)
        if row["failures"]:
            RECORD["module_origin_failures"].append({"order": index, "name": name,
                                                     "rules": row["failures"]})
            RECORD["original_first_failure"] = RECORD["original_first_failure"] or {
                "stage": "module_origin", "order": index, "name": name, "rule": row["failures"][0]}
    after = list(sys.modules)
    RECORD["modules_added_during_observation"] = sorted(set(after) - set(names))
    RECORD["modules_removed_during_observation"] = sorted(set(names) - set(after))
    need(set(after) == set(names), "same original no-new-module observation gate")
    RECORD["original_module_origin_stage_would_pass"] = RECORD["original_first_failure"] is None
    RECORD["stages_not_run"] = ["mapped-file content admission", "loaded-file content hashing",
                                "model/scientific modules", "original v3 full bootstrap"]
    # A false original gate remains false. Finishing a diagnostic never admits it.
    return True


def write_new(name, value, cap):
    tick()
    need(OWNED_OUTPUT and WORK is not None and name in ("LOADED_ORIGIN_DIAGNOSTIC.json", "DIAGNOSTIC_SUMMARY.json"),
         "two declared diagnostic artifacts")
    raw = canonical(value)
    need(0 < len(raw) <= cap <= 2 << 20, "bounded diagnostic artifact")
    path = WORK / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    IO["opens"] += 1
    IO["write_paths"].append(str(path))
    try:
        position = 0
        while position < len(raw):
            tick()
            count = os.write(fd, raw[position:position + 65536])
            need(count > 0, "positive diagnostic write")
            position += count
            IO["written_bytes"] += count
            need(IO["written_bytes"] <= (2 << 20) + 65536, "aggregate diagnostic output cap")
        os.fsync(fd)
    finally:
        os.close(fd)
        IO["closes"] += 1
    return pin(raw)


status = 1
try:
    script = Path(__file__).resolve(strict=True)
    attestation = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    WORK = attestation.parent
    need(attestation.name == "hepta-input-attestation.json"
         and WORK == script.parent / "work" and Path.cwd().resolve(strict=True) == WORK
         and inputs == script.parent / "inputs" and script.parent.parent == Path(BOOT["remote_root"]),
         "unchanged normal CPU600 source/work/input layout")
    need({p.name for p in inputs.iterdir()} == {"probe.json"}
         and {p.name for p in WORK.iterdir()} ==
             {"hepta-input-attestation.json", "hepta-process-resources.json"},
         "one tiny input and the two original reserved attestations")
    READ_ALLOWED.update(map(str, (script, inputs / "probe.json", attestation,
                                 WORK / "hepta-process-resources.json")))
    before, contents = {}, {}
    for name, path, cap in (("code", script, 262144), ("input", inputs / "probe.json", 1024),
                           ("attestation", attestation, 65536),
                           ("resources", WORK / "hepta-process-resources.json", 65536)):
        contents[name], before[name] = read_owned(path, cap)
    data, resource_receipt = json.loads(contents["attestation"]), json.loads(contents["resources"])
    identity = resource_receipt["identity"]
    need(resource_receipt["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
         and data["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
         and resource_receipt["profile"] == BOOT["process_profile"]
         and resource_receipt["source_imports_before_limits"] is False
         and resource_receipt["cgroup_enforced"] is False, "original CPU600 profile")
    need(set(identity) == {"job_id", "payload_sha256", "endpoint", "kernel_id", "session_id"}
         and all(type(v) is str and 0 < len(v) <= 512 for v in identity.values())
         and all(data[k] == v for k, v in identity.items())
         and script.parent.name == identity["job_id"], "same newly owned task identity")
    need(resource_receipt["code_sha256"] == before["code"]["pin"]["sha256"]
         and resource_receipt["python"] == sys.version
         and resource_receipt["python_executable"] == sys.executable
         and resource_receipt["pid"] == os.getpid(), "actual current child and whole code")
    need(set(data["router_binding"]) == {"task_id", "intent_sha256", "account_identity_sha256"}
         and all(type(data["router_binding"][k]) is str and len(data["router_binding"][k]) == 64
                 and set(data["router_binding"][k]) <= set("0123456789abcdef")
                 for k in ("intent_sha256", "account_identity_sha256")),
         "bounded public Router binding fields, no auth dictionary")
    need(data["router_binding"]["task_id"] == BOOT["task_id"]
         and data["router_binding"]["account_identity_sha256"] == BOOT["account_identity_sha256"]
         and data["manifest_sha256"] == BOOT["manifest_pin"]["sha256"]
         and data["all_file_bytes_verified_before_child"] is True
         and data["all_file_bytes_unchanged_after_child"] is None
         and data["input_root"] == str(inputs), "exact fresh task and original private attestation")
    expected_file = {"name": "probe.json", **BOOT["input_pin"]}
    need(data["files"] == [expected_file] and data["total_bytes"] == BOOT["input_pin"]["bytes"]
         and before["input"]["pin"] == BOOT["input_pin"]
         and json.loads(contents["input"])["owning_task"] == BOOT["task_id"], "one exact tiny input")
    limits = {}
    for name, maximum in {"CPU": (550, 560), "AS": (16 << 30, 16 << 30),
                          "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}.items():
        value = list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
        need(value == resource_receipt["actual_rlimits"][name]
             and all(type(v) is int and 0 <= v <= cap for v, cap in zip(value, maximum)),
             "same active resource limit " + name)
        limits[name] = value
    need(resource_receipt["nice"] == os.getpriority(os.PRIO_PROCESS, 0) >= 15
         and resource_receipt["affinity"] == sorted(os.sched_getaffinity(0))
         and len(resource_receipt["affinity"]) == 1, "same active priority and one CPU")
    OWNED_OUTPUT = True
    flag_names = ("debug", "inspect", "interactive", "optimize", "dont_write_bytecode",
                  "no_user_site", "no_site", "ignore_environment", "verbose", "bytes_warning",
                  "quiet", "hash_randomization", "isolated", "dev_mode", "utf8_mode",
                  "warn_default_encoding", "safe_path", "int_max_str_digits",
                  "gil", "thread_inherit_context", "context_aware_warnings")
    need(len(sys.path) <= 128 and all(type(p) is str and len(p) <= 4096 for p in sys.path),
         "bounded actual sys.path")
    RECORD.update(binding={"identity": identity, "router_binding": data["router_binding"],
                           "manifest_sha256": data["manifest_sha256"], "code_pin": before["code"]["pin"],
                           "expected_provision_key": BOOT["provision_key"],
                           "external_Root_ownership_join_performed": False},
                  python={"version": sys.version, "executable": sys.executable,
                          "prefix": sys.prefix, "base_prefix": sys.base_prefix,
                          "flags": {n: getattr(sys.flags, n) for n in flag_names if hasattr(sys.flags, n)},
                          "path": list(sys.path), "entry_dont_write_bytecode": ENTRY_DONT_WRITE_BYTECODE,
                          "effective_dont_write_bytecode": sys.dont_write_bytecode},
                  active_limits=limits, owned_before=before)
    source = WORK / "source"
    need(not source.exists() and not source.is_symlink(), "fresh empty comparison source directory")
    source.mkdir(mode=0o700)
    RECORD["empty_application_source_created"] = str(source)
    observe(source.resolve(strict=True), script)
    after = {}
    for name, path, cap in (("code", script, 262144), ("input", inputs / "probe.json", 1024),
                           ("attestation", attestation, 65536),
                           ("resources", WORK / "hepta-process-resources.json", 65536)):
        _, after[name] = read_owned(path, cap)
    need(after == before, "all four own files unchanged before diagnostic output")
    RECORD["owned_after"] = after
    RECORD["complete"] = True
    status = 0
except BaseException as exc:
    RECORD["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:1500]}
finally:
    FINAL = True
    record_pin = None
    try:
        need(IO["opens"] == IO["closes"], "all diagnostic descriptors closed")
        RECORD["io_before_output"] = dict(IO)
        RECORD["elapsed_seconds_before_output"] = time.monotonic() - START
        if OWNED_OUTPUT:
            record_pin = write_new("LOADED_ORIGIN_DIAGNOSTIC.json", RECORD, 2 << 20)
        summary = {"schema": RECORD["schema"], "complete": RECORD["complete"],
                   "first_error": RECORD["first_error"], "original_first_failure": RECORD.get("original_first_failure"),
                   "origin_failure_count": len(RECORD.get("module_origin_failures", [])),
                   "module_count": RECORD.get("module_count"), "runtime_admitted": False,
                   "old_v3_offender_reproduction_claimed": False, "diagnostic_pin": record_pin,
                   "loaded_module_contents_read": 0, "rejected_path_contents_read": 0,
                   "new_science_calls": 0, "provider_profile_unchanged": True}
        if OWNED_OUTPUT:
            write_new("DIAGNOSTIC_SUMMARY.json", summary, 65536)
        need(IO["opens"] == IO["closes"], "final diagnostic descriptors closed")
        tick()
    except BaseException as exc:
        status = 1
        RECORD["late_errors"].append({"type": type(exc).__name__, "message": str(exc)[:1000]})
    print(canonical({"complete": status == 0 and RECORD["complete"],
                     "diagnostic_pin": record_pin, "first_error": RECORD["first_error"],
                     "late_errors": RECORD["late_errors"], "new_science_calls": 0,
                     "runtime_admitted": False}).decode("ascii"), flush=True)
raise SystemExit(status)
