"""Create fixed joint-v2 PEN sources and approved AUTH after compile-only admission."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1"
SOURCE_INDEX = "e2744b2883e4e4108c0b66f74b96c2534c0edc9d"
# Root binds real publication commits in the exact reviewed CONFIG; no Git calls here.
SOURCE_NAME = "dynamic_joint_source_v2"
AUTH_NAME = "AUTH_dynamic_joint_v2.json"
FREEZE_PIN = {"bytes": 3450, "sha256": "9c1ef26b4c9290f9d11fad603d3289667fe2c9bbf6653fbc6b526400ee3d6c51"}
TEMPLATE_PIN = {"bytes": 4545, "sha256": "7e889899fab71908bcfb1943274d8ca80fd58d8618cce56def07af2349a5524e"}
RECEIPT = "MATERIALIZATION_DYNAMIC_JOINT_v2.json"
OUTPUTS = {"dynamic_joint_run_v2"}
PYTHON_NAMES = ["bootstrap.py","byte_inputs.py","pen_backoff_saved_inputs.py","pen_constrained_backoff.py","pen_dynamic_joint_checks_v2.py","pen_dynamic_joint_v2.py","pen_dynamic_two_stage.py","pen_joint_saved_v2.py","pen_numpy_epoch.py","pen_pair_critic.py","pen_pair_data.py","pen_pair_transport.py","pen_pair_verify.py","pen_stop_readout.py","recovered_runtime.py","run_saved_joint_v2.py"]
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, CFG, CONFIG_PIN, ROOT_CREATED = {}, {}, {}, None, False
NEW_DIR_IDENTITIES = {}
COMPILES = []
COMPILE_WORK = {"started": 0, "returned": 0, "input_bytes": 0}
IO = {"read_requested": 0, "read_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0,
      "metadata_calls": 0, "directory_entries": 0, "fsync_calls": 0}
FIRST = None

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def tick():
    need(time.monotonic() <= DEADLINE, "materialization_deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def hexword(value, length):
    return type(value) is str and len(value) == length and set(value) <= set("0123456789abcdef") and value != "0" * length

def stamp(s):
    return [str(v) for v in (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
                            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)]

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def remember(error):
    global FIRST
    if FIRST is None:
        FIRST = {"type": type(error).__name__, "message": str(error)}

def open_fd(key, path, flags, mode=0o600, directory=None):
    tick()
    need(key not in FD and IO["opens"] < 128, "descriptor_budget")
    IO["opens"] += 1
    fd = os.open(path, flags | os.O_NOFOLLOW, mode, dir_fd=directory)
    FD[key] = fd
    return fd

def close(key):
    fd = FD.pop(key, None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            CLEANUP.append({"key": key, "type": type(error).__name__, "message": str(error)})

def metadata(fd=None, directory=None, name=None):
    tick()
    need(IO["metadata_calls"] < 1024, "metadata_budget")
    IO["metadata_calls"] += 1
    return os.fstat(fd) if fd is not None else os.stat(name, dir_fd=directory, follow_symlinks=False)

def sync(fd):
    tick()
    need(IO["fsync_calls"] < 128, "fsync_budget")
    IO["fsync_calls"] += 1
    os.fsync(fd)

def names(fd):
    tick()
    result = set()
    with os.scandir(fd) as entries:
        for entry in entries:
            tick()
            IO["directory_entries"] += 1
            need(len(result) < 64 and IO["directory_entries"] <= 512, "directory_entry_budget")
            result.add(entry.name)
    return result

def top_inventory(fd):
    result = {}
    for name in sorted(names(fd)):
        s = metadata(directory=fd, name=name)
        need(stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode), "ordinary_old_root_member")
        result[name] = stamp(s)
    return result

def request_read(count):
    tick()
    need(0 <= count and IO["read_requested"] + count <= 1048576
         and IO["read_calls"] < 4096, "materialization_read_budget")
    IO["read_requested"] += count
    IO["read_calls"] += 1

def read_file(directory, name, wanted, expected_meta=None):
    before_cleanup = len(CLEANUP)
    fd = open_fd("member", name, os.O_RDONLY, directory=directory)
    try:
        s = metadata(fd=fd)
        meta = stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.geteuid()
             and stat.S_IMODE(s.st_mode) == 0o600 and s.st_size == wanted["bytes"],
             "ordinary_owned_0600_member:" + name)
        need(expected_meta is None or meta == expected_meta, "previous_metadata:" + name)
        need(stamp(metadata(directory=directory, name=name)) == meta, "initial_path_identity:" + name)
        chunks, count = [], 0
        while count < wanted["bytes"]:
            size = min(65536, wanted["bytes"] - count)
            request_read(size)
            raw = os.read(fd, size)
            IO["read_bytes"] += len(raw)
            need(bool(raw), "short_member:" + name)
            chunks.append(raw)
            count += len(raw)
        request_read(1)
        extra = os.read(fd, 1)
        IO["read_bytes"] += len(extra)
        need(not extra, "extra_member:" + name)
        raw = b"".join(chunks)
        need(pin(raw) == wanted, "full_member_pin:" + name)
        need(stamp(metadata(fd=fd)) == meta == stamp(metadata(directory=directory, name=name)),
             "stable_member:" + name)
    finally:
        close("member")
    need(len(CLEANUP) == before_cleanup, "read_close_error:" + name)
    return raw, meta

def write_new(directory, name, raw, key):
    tick()
    need(IO["write_bytes"] + len(raw) <= 524288, "materialization_write_budget")
    row = {"path": key, "expected": pin(raw), "opened": False,
           "written_bytes": 0, "synced": False, "complete": False}
    WRITE_PREFIX.append(row)
    before_cleanup = len(CLEANUP)
    fd = open_fd("new_member", name, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                 directory=directory)
    row["opened"] = True
    try:
        at = 0
        view = memoryview(raw)
        while at < len(view):
            tick()
            need(IO["write_calls"] < 4096, "write_call_budget")
            IO["write_calls"] += 1
            count = os.write(fd, view[at:])
            need(count > 0, "zero_length_write")
            IO["write_bytes"] += count
            row["written_bytes"] += count
            at += count
        sync(fd)
        row["synced"] = True
    finally:
        close("new_member")
    need(len(CLEANUP) == before_cleanup, "write_close_error:" + name)
    row["complete"] = True

def verify_old_root(include_receipt=False):
    global AFTER
    additions = {SOURCE_NAME, AUTH_NAME} | ({RECEIPT} if include_receipt else set())
    need(names(FD["root"]) == set(INITIAL) | additions, "only_fixed_root_additions")
    for name, expected in NEW_DIR_IDENTITIES.items():
        need(stamp(metadata(directory=FD["root"], name=name))[:5] == expected,
             "new_directory_path_identity:" + name)
    AFTER = {name: stamp(metadata(directory=FD["root"], name=name)) for name in sorted(INITIAL)}
    need(AFTER == INITIAL, "old_top_level_metadata_unchanged")
    need(stamp(metadata(fd=FD["root"])) ==
         stamp(metadata(directory=FD["parent"], name=os.path.basename(ROOT))), "root_path_binding")

def preflight():
    global CFG, CONFIG_PIN
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1, "isolated_materializer")
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and hexword(sys.argv[2], 64),
         "exact_configuration_arguments")
    size = int(sys.argv[1])
    need(1 <= size <= 393216, "bounded_configuration")
    request_read(size + 1)
    raw_cfg = sys.stdin.buffer.read(size + 1)
    IO["read_bytes"] += len(raw_cfg)
    CONFIG_PIN = pin(raw_cfg)
    need(len(raw_cfg) == size and sha(raw_cfg) == sys.argv[2], "full_configuration_identity")
    parsed = parse(raw_cfg)
    need(type(parsed) is dict, "configuration_object")
    CFG = parsed
    need(set(CFG) == {"schema", "materialization_approved", "root", "source_index",
                     "source_publication", "approval_publication", "rows",
                     "authority_template", "authority"}, "fixed_configuration_keys")
    need(CFG["schema"] == "hepta.pen-dynamic.joint-materialization-config.v2"
         and CFG["materialization_approved"] is True and CFG["root"] == ROOT
         and CFG["source_index"] == SOURCE_INDEX
         and hexword(CFG["source_publication"], 40)
         and hexword(CFG["approval_publication"], 40), "exact_Root_configuration")
    rows = CFG["rows"]
    need(type(rows) is list and len(rows) == 24, "fixed_twenty_four_sources")
    values, expected = {}, set()
    for row in rows:
        need(type(row) is dict and set(row) == {"directory", "name", "content", "pin"},
             "fixed_source_row_keys")
        name = row["name"]
        need(type(name) is str and name not in ("", ".", "..") and "/" not in name
             and "\\" not in name and row["directory"] == SOURCE_NAME and name not in expected,
             "flat_unique_source_member")
        raw = row["content"].encode("utf-8", errors="strict")
        need(pin(raw) == row["pin"], "embedded_source_bytes:" + name)
        values[SOURCE_NAME + "/" + name] = raw
        expected.add(name)
    need(sum(len(raw) for raw in values.values()) == 296144, "fixed_source_bytes")
    need(pin(values[SOURCE_NAME + "/SOURCE_FREEZE.json"]) == FREEZE_PIN, "exact_frozen_manifest")
    freeze = parse(values[SOURCE_NAME + "/SOURCE_FREEZE.json"])
    need(freeze["schema"] == "hepta.pen-dynamic.joint-saved-execution-freeze.v2"
         and freeze["source_root"] == ROOT + "/" + SOURCE_NAME
         and set(freeze["files"]) == expected - {"SOURCE_FREEZE.json"}, "exact_freeze_inventory")
    for name, expected_pin in freeze["files"].items():
        need(pin(values[SOURCE_NAME + "/" + name]) == expected_pin, "source_freeze_join:" + name)
    template_raw = CFG["authority_template"].encode("utf-8")
    need(pin(template_raw) == TEMPLATE_PIN, "original_authority_template")
    template = parse(template_raw)
    authority = CFG["authority"]
    need(type(authority) is dict and set(authority) == {"directory", "name", "content", "pin"}
         and authority["directory"] == "root" and authority["name"] == AUTH_NAME
         and type(authority["content"]) is str, "exact_authority_target")
    auth_raw = authority["content"].encode("utf-8", errors="strict")
    need(1 <= len(auth_raw) <= 16384 and pin(auth_raw) == authority["pin"], "approved_authority_bytes")
    auth = parse(auth_raw)
    expected_auth = dict(template)
    expected_auth.update(approved=True, source_publication=CFG["source_publication"])
    need(type(auth) is dict and set(auth) == set(template)
         and json.dumps(auth, sort_keys=True, separators=(",", ":"), allow_nan=False)
         == json.dumps(expected_auth, sort_keys=True, separators=(",", ":"), allow_nan=False),
         "unchanged_stage_authority_contract")
    need(size + 1 + 2 * (296144 + len(auth_raw)) + 50 + 65536 + 1 <= 1048576,
         "full_payload_passes_and_max_receipt_within_read_cap")
    values["root/" + AUTH_NAME] = auth_raw
    need(sorted(name for name in expected if name.endswith(".py")) == PYTHON_NAMES,
         "fixed_sixteen_Python_sources")
    for name in PYTHON_NAMES:
        tick()
        raw = values[SOURCE_NAME + "/" + name]
        row = {"name": name, "pin": pin(raw), "started": True, "returned": False}
        COMPILES.append(row)
        COMPILE_WORK["started"] += 1
        COMPILE_WORK["input_bytes"] += len(raw)
        need(COMPILE_WORK["started"] <= 16, "compile_call_budget")
        code = None
        try:
            code = compile(raw, name, "exec", dont_inherit=True, optimize=0)
            row["returned"] = True
            COMPILE_WORK["returned"] += 1
        finally:
            del code
        tick()
    need(COMPILE_WORK["started"] == COMPILE_WORK["returned"] == 16,
         "all_sixteen_compile_only_admissions")
    return values, expected, authority

def main():
    global INITIAL, ROOT_CREATED
    values, expected, authority = preflight()
    parent = open_fd("ancestor0", "/", os.O_RDONLY | os.O_DIRECTORY)
    for number, part in enumerate(os.path.dirname(ROOT).strip("/").split("/"), 1):
        key = "parent" if number == 3 else "ancestor" + str(number)
        parent = open_fd(key, part, os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    s = metadata(directory=parent, name=os.path.basename(ROOT))
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), "ordinary_existing_owned_root")
    root = open_fd("root", os.path.basename(ROOT), os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    INITIAL = top_inventory(root)
    need(len(INITIAL) <= 61, "bounded_previous_root_inventory")
    need(not set(INITIAL) & (OUTPUTS | {SOURCE_NAME, AUTH_NAME, RECEIPT}),
         "create_only_source_authority_and_absent_runner_outputs")
    for directory in (SOURCE_NAME,):
        tick()
        os.mkdir(directory, 0o700, dir_fd=root)
        fd = open_fd(directory, directory, os.O_RDONLY | os.O_DIRECTORY, directory=root)
        s = metadata(fd=fd)
        need(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700, "owned_new_directory")
        NEW_DIR_IDENTITIES[directory] = stamp(s)[:5]
    rows = CFG["rows"] + [authority]
    for row in rows:
        directory, name = row["directory"], row["name"]
        key = directory + "/" + name
        write_new(FD[directory], name, values[key], key)
        raw, meta = read_file(FD[directory], name, row["pin"])
        need(raw == values[key], "first_full_readback:" + key)
        WRITES[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
    need(names(FD[SOURCE_NAME]) == expected, "exact_new_directory_inventory")
    sync(FD[SOURCE_NAME])
    for row in rows:
        directory, name = row["directory"], row["name"]
        key = directory + "/" + name
        raw, meta = read_file(FD[directory], name, row["pin"], WRITES[key]["metadata"])
        FINAL[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
        need(raw == values[key] and FINAL[key] == WRITES[key], "last_full_readback:" + key)
    verify_old_root()
    sync(root)
    sync(parent)
    for key in (SOURCE_NAME,):
        close(key)
    need(not CLEANUP, "materialization_close_error")

try:
    main()
except BaseException as error:
    remember(error)
finally:
    DEADLINE = START + 50
    for key in list(FD):
        if key not in ("root", "parent"):
            close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("materialization_cleanup_errors"))

result = {"schema": "hepta.pen-dynamic.joint-source-materialization.v2",
          "complete": FIRST is None and len(WRITES) == 25 and FINAL == WRITES and not CLEANUP
          and COMPILE_WORK["started"] == COMPILE_WORK["returned"] == 16,
          "root": ROOT, "root_created": ROOT_CREATED, "source": ROOT + "/" + SOURCE_NAME,
          "authority": ROOT + "/" + AUTH_NAME, "config_pin": CONFIG_PIN,
          "source_index": SOURCE_INDEX, "compile_only": COMPILES, "compile_work": COMPILE_WORK,
          "source_publication": CFG.get("source_publication"),
          "approval_publication": CFG.get("approval_publication"), "source_freeze": FREEZE_PIN,
          "old_top_level_before": INITIAL, "old_top_level_after": AFTER,
          "new_directory_identities": NEW_DIR_IDENTITIES,
          "new_files": WRITES, "final_readback": FINAL, "written_prefix": list(WRITE_PREFIX),
          "first_error": FIRST, "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "old_files_opened_for_write": 0, "candidate_imports": 0, "candidate_execs": 0,
          "candidate_pyc_writes": 0, "scientific_checks": 0, "training_calls": 0, "network_calls": 0,
          "subprocesses": 0, "model_calls": 0, "runner_outputs_created": 0}
receipt_pin, receipt_error, final_inventory_complete = None, None, False
try:
    need("root" in FD, "root_descriptor_for_failure_receipt")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 65536, "bounded_materialization_receipt")
    write_new(FD["root"], RECEIPT, raw, RECEIPT)
    returned, _ = read_file(FD["root"], RECEIPT, pin(raw))
    need(returned == raw, "receipt_full_readback")
    receipt_pin = pin(raw)
    sync(FD["root"])
    if result["complete"]:
        verify_old_root(include_receipt=True)
        final_inventory_complete = True
except BaseException as error:
    receipt_error = {"type": type(error).__name__, "message": str(error)}
    remember(error)
finally:
    for key in list(FD):
        close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("late_materialization_cleanup_errors"))
ok = result["complete"] and final_inventory_complete and FIRST is None and not CLEANUP and receipt_error is None
summary = {"schema": "hepta.pen-dynamic.joint-materialization-summary.v2", "complete": ok,
           "receipt": ROOT + "/" + RECEIPT, "receipt_pin": receipt_pin,
           "first_error": FIRST, "receipt_error": receipt_error, "cleanup_errors": CLEANUP,
           "final_inventory_complete": final_inventory_complete, "IO": IO,
           "written_prefix": WRITE_PREFIX, "compile_only": COMPILES, "compile_work": COMPILE_WORK,
           "elapsed_seconds": time.monotonic() - START}
summary_text = json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False)
need(len(summary_text.encode("utf-8")) + 1 <= 131072, "bounded_final_stdout")
print(summary_text, flush=True)
sys.exit(0 if ok else 1)
