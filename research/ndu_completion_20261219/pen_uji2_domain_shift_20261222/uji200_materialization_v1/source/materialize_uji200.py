"""Create only the frozen UJI200 source and Root-approved comparison authority."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1"
SOURCE_NAME = "fixed48_source_v1"
AUTH_NAME = "AUTH_fixed48_v1.json"
FREEZE_PIN = {"bytes": 2049, "sha256": "7659a94995a21d2ae02af4e5a383fda542af02db38c0b831ede4e448d273024f"}
TEMPLATE_PIN = {"bytes": 702, "sha256": "a9b809d373e22abbf5c57d2da2a03379fd4a673ed2f64f33bfd269c6d421ccbc"}
RECEIPT = "MATERIALIZATION_UJI200_v1.json"
OUTPUTS = {"fixed48_run_v1"}
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, CFG, CONFIG_PIN, ROOT_CREATED = {}, {}, {}, None, False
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
        FIRST = {"type": type(error).__name__, "message": str(error)[:2000]}

def open_fd(key, path, flags, mode=0o600, directory=None):
    tick()
    need(key not in FD and len(FD) < 16 and IO["opens"] < 128, "descriptor_budget")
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
            CLEANUP.append({"key": key, "type": type(error).__name__, "message": str(error)[:2000]})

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
    need(sys.executable == "/usr/bin/python3.14" and __debug__ and
         sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_fixed_materializer")
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and hexword(sys.argv[2], 64),
         "exact_configuration_arguments")
    size = int(sys.argv[1])
    need(1 <= size <= 524288, "bounded_configuration")
    request_read(size + 1)
    raw_cfg = sys.stdin.buffer.read(size + 1)
    IO["read_bytes"] += len(raw_cfg)
    CONFIG_PIN = pin(raw_cfg)
    need(len(raw_cfg) == size and sha(raw_cfg) == sys.argv[2], "full_configuration_identity")
    parsed = parse(raw_cfg)
    need(type(parsed) is dict, "configuration_object")
    CFG = parsed
    need(set(CFG) == {"schema", "materialization_approved", "root", "source_publication",
                     "approval_publication", "rows", "authority_template", "authority"}
         and CFG["schema"] == "hepta.uji200.materialization-config.v1"
         and CFG["materialization_approved"] is True and CFG["root"] == ROOT
         and hexword(CFG["source_publication"], 40)
         and hexword(CFG["approval_publication"], 40), "exact_Root_configuration")
    rows = CFG["rows"]
    need(type(rows) is list and len(rows) == 18, "fixed_eighteen_sources")
    values, expected = {}, set()
    for row in rows:
        need(type(row) is dict and set(row) == {"directory", "name", "pin", "content"},
             "fixed_source_row_schema")
        name = row["name"]
        need(type(name) is str and name not in ("", ".", "..") and "/" not in name
             and "\\" not in name and "\x00" not in name and row["directory"] == SOURCE_NAME
             and name not in expected and type(row["content"]) is str,
             "flat_unique_source_member")
        raw = row["content"].encode("utf-8", errors="strict")
        need(pin(raw) == row["pin"], "embedded_source_bytes:" + name)
        values[SOURCE_NAME + "/" + name] = raw
        expected.add(name)
    need(sum(len(raw) for raw in values.values()) == 249435, "fixed_source_bytes")
    need(pin(values[SOURCE_NAME + "/SOURCE_FREEZE.json"]) == FREEZE_PIN, "exact_frozen_manifest")
    freeze = parse(values[SOURCE_NAME + "/SOURCE_FREEZE.json"])
    need(freeze["schema"] == "hepta.uji200.source-freeze.v1"
         and freeze["source_root"] == ROOT + "/" + SOURCE_NAME
         and set(freeze["files"]) == expected - {"SOURCE_FREEZE.json"}, "exact_freeze_inventory")
    for name, expected_pin in freeze["files"].items():
        need(pin(values[SOURCE_NAME + "/" + name]) == expected_pin, "source_freeze_join:" + name)
    template_raw = CFG["authority_template"].encode("utf-8")
    need(pin(template_raw) == TEMPLATE_PIN, "original_authority_template")
    template = parse(template_raw)
    authority = CFG["authority"]
    need(type(authority) is dict and set(authority) == {"directory", "name", "pin", "content"}
         and authority["directory"] == "root" and authority["name"] == AUTH_NAME
         and type(authority["content"]) is str, "exact_authority_target")
    auth_raw = authority["content"].encode("utf-8", errors="strict")
    need(1 <= len(auth_raw) <= 65536 and pin(auth_raw) == authority["pin"], "approved_authority_bytes")
    auth = parse(auth_raw)
    mutable = {"approved", "source_publication", "data_results_review_complete",
               "parity_results_review_complete", "prerequisites"}
    need(type(auth) is dict and set(auth) == set(template) and
         all(auth[key] == value for key, value in template.items() if key not in mutable)
         and auth["approved"] is auth["data_results_review_complete"] is
             auth["parity_results_review_complete"] is True
         and auth["source_publication"] == CFG["source_publication"],
         "unchanged_UJI200_authority_contract")
    need(type(auth["prerequisites"]) is dict and set(auth["prerequisites"]) == {"data", "parity"},
         "two_actual_Root_prerequisites")
    for stage, result_cap in (("data", 2 * 1024**2), ("parity", 6 * 1024**2)):
        binding = auth["prerequisites"][stage]
        need(type(binding) is dict and set(binding) == {"publication", "H", "RESULT", "MANIFEST"}
             and hexword(binding["publication"], 40), "actual_prior_publication:" + stage)
        prior = binding["H"]
        need(type(prior) is dict and set(prior) == {"job_id", "request_digest", "exit_code",
             "complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof", "timed_out", "cancelled"}
             and type(prior["job_id"]) is str and 1 <= len(prior["job_id"]) <= 128
             and hexword(prior["request_digest"], 64)
             and type(prior["exit_code"]) is int and prior["exit_code"] == 0
             and all(prior[key] is True for key in
                 ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"))
             and prior["timed_out"] is prior["cancelled"] is False, "closed_actual_prior_H:" + stage)
        for name, cap in (("RESULT", result_cap), ("MANIFEST", 65536)):
            item = binding[name]
            need(type(item) is dict and set(item) == {"bytes", "sha256"}
                 and type(item["bytes"]) is int and 0 < item["bytes"] <= cap
                 and hexword(item["sha256"], 64), "actual_prior_whole_pin:" + stage + ":" + name)
    values["root/" + AUTH_NAME] = auth_raw
    return values, expected, authority


def main():
    global INITIAL, ROOT_CREATED
    values, expected, authority = preflight()
    os.umask(0o077)
    parent = open_fd("ancestor0", "/", os.O_RDONLY | os.O_DIRECTORY)
    for number, part in enumerate(os.path.dirname(ROOT).strip("/").split("/"), 1):
        key = "parent" if number == 3 else "ancestor" + str(number)
        parent = open_fd(key, part, os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    s = metadata(directory=parent, name=os.path.basename(ROOT))
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), "ordinary_existing_owned_root")
    root = open_fd("root", os.path.basename(ROOT), os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    need(stamp(metadata(fd=root)) == stamp(s), "opened_existing_root_identity")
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

result = {"schema": "hepta.uji200.source-materialization.v1",
          "complete": FIRST is None and len(WRITES) == 19 and FINAL == WRITES and not CLEANUP,
          "root": ROOT, "root_created": ROOT_CREATED, "source": ROOT + "/" + SOURCE_NAME,
          "authority": ROOT + "/" + AUTH_NAME, "config_pin": CONFIG_PIN,
          "source_publication": CFG.get("source_publication"),
          "approval_publication": CFG.get("approval_publication"), "source_freeze": FREEZE_PIN,
          "old_top_level_before": INITIAL, "old_top_level_after": AFTER,
          "new_directory_identities": NEW_DIR_IDENTITIES,
          "new_files": WRITES, "final_readback": FINAL, "written_prefix": list(WRITE_PREFIX),
          "first_error": FIRST, "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "old_files_opened_for_write": 0, "candidate_imports": 0, "network_calls": 0,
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
    receipt_error = {"type": type(error).__name__, "message": str(error)[:2000]}
    remember(error)
finally:
    for key in list(FD):
        close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("late_materialization_cleanup_errors"))
ok = result["complete"] and final_inventory_complete and FIRST is None and not CLEANUP and receipt_error is None
summary = {"schema": "hepta.uji200.materialization-summary.v1", "complete": ok,
           "receipt": ROOT + "/" + RECEIPT, "receipt_pin": receipt_pin,
           "first_error": FIRST, "receipt_error": receipt_error, "cleanup_errors": CLEANUP,
           "final_inventory_complete": final_inventory_complete, "IO": IO,
           "written_prefix": WRITE_PREFIX, "elapsed_seconds": time.monotonic() - START}
summary_raw = json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False)
need(len(summary_raw.encode("utf-8")) <= 65536, "bounded_final_summary")
print(summary_raw, flush=True)
sys.exit(0 if ok else 1)
