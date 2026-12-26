"""Create only the exact Q52 native source files; no AUTH and no payload execution."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-exact-f64-simplex-q52-native-282018167c22-v1"
SOURCE_DIRECTORY = "source_v1"
PACKAGE_INDEX = {"name":"INDEX.json","blob":"890923d544b5639f25d3bf8b967ab8c28b4824cf","bytes":15854,"sha256":"1a188ffe82f5f113d22ce55ab6e53b821862a1ab6a54e22181419d28ec4231ec"}
FREEZE_PIN = {"bytes":2523,"sha256":"831b87e4888fb6b44985d29794cf1b332f85ac3ffc60e9578e705f7e4179bef5"}
BUNDLE_PIN = {"bytes":400484,"sha256":"f1b42e7168123005429d276ce90c21ff1c6268f27c136712012cde29dcb17da0"}
PYTHON_NAMES = ["build_profile.py","byte_inputs.py","owned_command.py","q52_checks.py","q52_disk.py","q52_start.py","run_q52_native.py","worker_checks.py"]
RECEIPT = "Q52_SOURCE_MATERIALIZATION.json"
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
CFG, CONFIG_PIN, ROOT_CREATED, SYNTAX = {}, None, False, []
NEW_DIR_IDENTITIES = {}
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

def request_read(count):
    tick()
    need(0 <= count and IO["read_requested"] + count <= 2097152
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

def verify_new_root(include_receipt=False):
    expected = {SOURCE_DIRECTORY} | ({RECEIPT} if include_receipt else set())
    need(ROOT_CREATED and names(FD["root"]) == expected, "only_fixed_new_root_members")
    need(stamp(metadata(directory=FD["root"], name=SOURCE_DIRECTORY))[:5] ==
         NEW_DIR_IDENTITIES[SOURCE_DIRECTORY], "source_directory_path_identity")
    need(stamp(metadata(fd=FD["root"])) ==
         stamp(metadata(directory=FD["parent"], name=os.path.basename(ROOT))), "root_path_binding")

def preflight():
    global CFG, CONFIG_PIN
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1 and sys.executable == "/usr/bin/python3.14",
         "isolated_original_Python_path")
    need(len(sys.argv) == 3 and sys.argv[1] == str(BUNDLE_PIN["bytes"]) and
         sys.argv[2] == BUNDLE_PIN["sha256"], "fixed_bundle_arguments")
    size = int(sys.argv[1])
    need(1 <= size <= 524288, "bounded_source_bundle")
    request_read(size + 1)
    raw_cfg = sys.stdin.buffer.read(size + 1)
    IO["read_bytes"] += len(raw_cfg)
    CONFIG_PIN = pin(raw_cfg)
    need(CONFIG_PIN == BUNDLE_PIN, "full_fixed_bundle_identity")
    CFG = parse(raw_cfg)
    need(type(CFG) is dict and CFG["schema"] == "hepta.q52-native.materialization-config.v1"
         and CFG["root"] == ROOT and
         CFG["operation"] == "create_only_fixed_sources_without_AUTH" and
         CFG["scientific_package_index"] == PACKAGE_INDEX, "fixed_source_only_configuration")
    rows = CFG["rows"]
    need(type(rows) is list and len(rows) == 18, "fixed_eighteen_source_files")
    values, expected = {}, set()
    for row in rows:
        name = row["name"]
        need(type(name) is str and 1 <= len(name) <= 128 and name not in (".", "..")
             and "/" not in name and "\\" not in name and "\x00" not in name
             and row["directory"] == SOURCE_DIRECTORY and name not in expected,
             "flat_unique_source_member")
        raw = row["content"].encode("utf-8", errors="strict")
        need(pin(raw) == row["pin"], "embedded_source_bytes:" + name)
        values[name] = raw
        expected.add(name)
    need(sum(map(len, values.values())) == 374708, "exact_total_source_bytes")
    need(pin(values["SOURCE_FREEZE.json"]) == FREEZE_PIN, "exact_frozen_manifest")
    freeze = parse(values["SOURCE_FREEZE.json"])
    need(freeze["schema"] == "hepta.q52-native.source-freeze.v1"
         and freeze["source_root"] == ROOT + "/" + SOURCE_DIRECTORY
         and set(freeze["files"]) == expected - {"SOURCE_FREEZE.json"}, "exact_freeze_inventory")
    for name, wanted in freeze["files"].items():
        need(pin(values[name]) == wanted, "source_freeze_join:" + name)
    need(sorted(n for n in expected if n.endswith(".py")) == PYTHON_NAMES,
         "fixed_eight_Python_sources")
    for name in PYTHON_NAMES:
        tick()
        compile(values[name], ROOT + "/" + SOURCE_DIRECTORY + "/" + name,
                "exec", dont_inherit=True, optimize=0)
        SYNTAX.append({"name": name, "pin": pin(values[name]),
                       "compile_only": True, "executed": False})
    need(len(SYNTAX) == 8, "all_Python_compile_only_before_any_write")
    return values, expected

def main():
    global ROOT_CREATED
    values, expected = preflight()
    os.umask(0o077)
    parent = open_fd("ancestor0", "/", os.O_RDONLY | os.O_DIRECTORY)
    for number, part in enumerate(os.path.dirname(ROOT).strip("/").split("/"), 1):
        key = "parent" if number == 3 else "ancestor" + str(number)
        parent = open_fd(key, part, os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    try:
        metadata(directory=parent, name=os.path.basename(ROOT))
    except FileNotFoundError:
        pass
    else:
        raise RuntimeError("new_materialization_root_must_be_absent")
    tick()
    os.mkdir(os.path.basename(ROOT), 0o700, dir_fd=parent)
    ROOT_CREATED = True
    root = open_fd("root", os.path.basename(ROOT), os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    root_info = metadata(fd=root)
    need(stat.S_ISDIR(root_info.st_mode) and root_info.st_uid == os.geteuid()
         and stat.S_IMODE(root_info.st_mode) == 0o700, "owned_new_root")
    tick()
    os.mkdir(SOURCE_DIRECTORY, 0o700, dir_fd=root)
    source = open_fd(SOURCE_DIRECTORY, SOURCE_DIRECTORY, os.O_RDONLY | os.O_DIRECTORY, directory=root)
    info = metadata(fd=source)
    need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
         "owned_new_source_directory")
    NEW_DIR_IDENTITIES[SOURCE_DIRECTORY] = stamp(info)[:5]
    for row in CFG["rows"]:
        name, key = row["name"], SOURCE_DIRECTORY + "/" + row["name"]
        write_new(source, name, values[name], key)
        raw, meta = read_file(source, name, row["pin"])
        need(raw == values[name], "first_full_readback:" + key)
        WRITES[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
    need(names(source) == expected, "exact_new_source_inventory")
    sync(source)
    for row in CFG["rows"]:
        name, key = row["name"], SOURCE_DIRECTORY + "/" + row["name"]
        raw, meta = read_file(source, name, row["pin"], WRITES[key]["metadata"])
        FINAL[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
        need(raw == values[name] and FINAL[key] == WRITES[key], "last_full_readback:" + key)
    verify_new_root()
    sync(root)
    sync(parent)
    close(SOURCE_DIRECTORY)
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

result = {"schema": "hepta.q52-native.source-materialization.v1",
          "complete": FIRST is None and len(WRITES) == 18 and FINAL == WRITES and not CLEANUP,
          "root": ROOT, "root_created": ROOT_CREATED, "source": ROOT + "/" + SOURCE_DIRECTORY,
          "config_pin": CONFIG_PIN, "scientific_package_index": PACKAGE_INDEX,
          "source_freeze": FREEZE_PIN, "new_directory_identities": NEW_DIR_IDENTITIES,
          "compile_only_sources": SYNTAX, "new_files": WRITES, "final_readback": FINAL,
          "written_prefix": list(WRITE_PREFIX), "first_error": FIRST,
          "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "existing_files_opened_for_write": 0, "AUTH_files_created": 0,
          "candidate_imports": 0, "network_calls": 0, "subprocesses": 0,
          "rustc_calls": 0, "Owner_calls": 0, "model_calls": 0,
          "PEN_UJI_reads": 0, "runner_outputs_created": 0}
receipt_pin, receipt_error, final_inventory_complete = None, None, False
try:
    need(ROOT_CREATED and "root" in FD, "new_root_descriptor_for_receipt")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 65536, "bounded_materialization_receipt")
    write_new(FD["root"], RECEIPT, raw, RECEIPT)
    returned, _ = read_file(FD["root"], RECEIPT, pin(raw))
    need(returned == raw, "receipt_full_readback")
    receipt_pin = pin(raw)
    sync(FD["root"])
    if result["complete"]:
        verify_new_root(include_receipt=True)
        final_inventory_complete = True
except BaseException as error:
    receipt_error = {"type": type(error).__name__, "message": str(error)}
    remember(error)
finally:
    for key in list(FD):
        close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("late_materialization_cleanup_errors"))
if time.monotonic() > DEADLINE:
    remember(RuntimeError("materialization_final_deadline"))
ok = result["complete"] and final_inventory_complete and FIRST is None and not CLEANUP and receipt_error is None
summary = {"schema": "hepta.q52-native.materialization-summary.v1", "complete": ok,
           "receipt": ROOT + "/" + RECEIPT, "receipt_pin": receipt_pin,
           "first_error": FIRST, "receipt_error": receipt_error, "cleanup_errors": CLEANUP,
           "final_inventory_complete": final_inventory_complete, "IO": IO,
           "written_prefix": WRITE_PREFIX, "elapsed_seconds": time.monotonic() - START}
print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
sys.exit(0 if ok else 1)
