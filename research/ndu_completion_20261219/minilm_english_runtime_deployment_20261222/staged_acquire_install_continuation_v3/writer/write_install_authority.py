"""Write only the approved fixed MiniLM install authority; never run the installer."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2"
SOURCE_NAME, TRANSPORT_NAME = "source_v3", "transport_v3"
AUTH_NAME, ACQUIRE_NAME = "AUTH.install.json", "AUTH.acquire.json"
PARENT_SOURCE_PUBLICATION = "d53c5c004ca264c8bfbb430912f2db272bf0f404"
FREEZE_PIN = {"bytes":2594,"sha256":"0490be6e672eb3286bf37e704c52ab329d500c78ff614d1d8822319f6288b6ae"}
INSTALL_TEMPLATE_PIN = {"bytes":9763,"sha256":"0775da5617b7760f94ce033adafe41392467a149a847cfa2f351c2b0352d80f3"}
ACQUIRE_TEMPLATE_PIN = {"bytes":9625,"sha256":"909ae3c615f93879dd8c799b702b7b92593eeb225eff26fa4c754984470fed92"}
RECEIPT = "MATERIALIZATION_INSTALL_AUTH_v2.json"
OUTPUTS = {"install_v3", "venv_v1"}
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, TRANSPORT_BEFORE, TRANSPORT_AFTER = {}, {}, {}, {}
CFG, CONFIG_PIN = {}, None
INPUTS_BEFORE, INPUTS_AFTER = {}, {}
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
    need(IO["write_bytes"] + len(raw) <= 262144, "materialization_write_budget")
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

def verify_existing(include_receipt=False):
    global AFTER, TRANSPORT_AFTER
    additions = {RECEIPT} if include_receipt else set()
    need(names(FD["root"]) == set(INITIAL) | additions, "only_receipt_added_to_root")
    need(names(FD[TRANSPORT_NAME]) == set(TRANSPORT_BEFORE) | {AUTH_NAME},
         "only_install_authority_added_to_transport")
    AFTER = {name: stamp(metadata(directory=FD["root"], name=name)) for name in sorted(INITIAL)}
    for name, original in INITIAL.items():
        observed = AFTER[name]
        need((observed[:6] == original[:6] if name == TRANSPORT_NAME else observed == original),
             "old_root_member_unchanged:" + name)
    TRANSPORT_AFTER = {name: stamp(metadata(directory=FD[TRANSPORT_NAME], name=name))
                       for name in sorted(TRANSPORT_BEFORE)}
    need(TRANSPORT_AFTER == TRANSPORT_BEFORE, "old_transport_members_unchanged")
    for key, parent, name in (("root", "parent", os.path.basename(ROOT)),
                              (SOURCE_NAME, "root", SOURCE_NAME),
                              (TRANSPORT_NAME, "root", TRANSPORT_NAME)):
        need(stamp(metadata(fd=FD[key])) == stamp(metadata(directory=FD[parent], name=name)),
             "held_directory_path_identity:" + key)

def bounded_pin(value, cap, label):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= cap
         and hexword(value["sha256"], 64), "bounded_pin:" + label)

def prior_binding(binding, continuation=False):
    required = {"accepted_by_Root", "H", "manifest_pin", "result_pin", "publication", "Root_review"}
    if continuation:
        required.add("acquired_inputs_pin")
    need(type(binding) is dict and set(binding) == required
         and binding["accepted_by_Root"] is True and hexword(binding["publication"], 40)
         and type(binding["Root_review"]) is dict and bool(binding["Root_review"]),
         "Root_accepted_original_acquisition_binding")
    H = binding["H"]
    need(type(H) is dict and type(H.get("job_id")) is str and 1 <= len(H["job_id"]) <= 128
         and hexword(H.get("request_digest"), 64)
         and type(H.get("exit_code")) is int and H["exit_code"] == 0
         and all(H.get(k) is True for k in
                 ("complete", "durable", "terminal", "stdout_eof", "stderr_eof"))
         and H.get("timed_out", False) is False and H.get("cancelled", False) is False,
         "closed_prior_H0_with_dual_EOF")
    bounded_pin(binding["manifest_pin"], 65536, "acquisition_manifest")
    bounded_pin(binding["result_pin"], 32 * 1024**2 if continuation else 4 * 1024**2, "acquisition_result")
    if continuation:
        bounded_pin(binding["acquired_inputs_pin"], 2 * 1024**2, "acquired_inputs")

def preflight():
    global CFG, CONFIG_PIN
    need(sys.executable == "/usr/bin/python3.14" and __debug__ and
         sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_fixed_authority_writer")
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and hexword(sys.argv[2], 64),
         "exact_configuration_arguments")
    size = int(sys.argv[1])
    need(1 <= size <= 262144, "bounded_configuration")
    request_read(size + 1)
    raw_cfg = sys.stdin.buffer.read(size + 1)
    IO["read_bytes"] += len(raw_cfg)
    CONFIG_PIN = pin(raw_cfg)
    need(len(raw_cfg) == size and sha(raw_cfg) == sys.argv[2], "full_configuration_identity")
    parsed = parse(raw_cfg)
    need(type(parsed) is dict, "configuration_object")
    CFG = parsed
    need(set(CFG) == {"schema", "writer_approved", "root",
         "source_publication", "approval_publication", "source_freeze_content",
         "install_template", "acquire_template", "acquire_authority_pin", "install_authority"}
         and CFG["schema"] == "hepta.minilm.install-authority-config.v2"
         and CFG["writer_approved"] is True and CFG["root"] == ROOT
         and hexword(CFG["source_publication"], 40)
          and CFG["source_publication"] != PARENT_SOURCE_PUBLICATION
         and hexword(CFG["approval_publication"], 40), "exact_Root_configuration")
    documents = {}
    for key, expected in (("source_freeze_content", FREEZE_PIN),
                           ("install_template", INSTALL_TEMPLATE_PIN),
                           ("acquire_template", ACQUIRE_TEMPLATE_PIN)):
        need(type(CFG[key]) is str, "fixed_embedded_document:" + key)
        raw = CFG[key].encode("utf-8", errors="strict")
        need(pin(raw) == expected, "exact_original_document:" + key)
        documents[key] = parse(raw)
    freeze = documents["source_freeze_content"]
    need(freeze["schema"] == "hepta.minilm.continued-deployment-source-freeze.v1"
         and freeze["source"] == ROOT + "/" + SOURCE_NAME and len(freeze["files"]) == 17,
         "fixed_original_source_freeze")
    source_pins = dict(freeze["files"]) | {"SOURCE_FREEZE.json": FREEZE_PIN}
    need(sum(p["bytes"] for p in source_pins.values()) == 180333, "fixed_eighteen_source_bytes")
    for name, expected in source_pins.items():
        need(type(name) is str and name not in ("", ".", "..") and "/" not in name
             and "\\" not in name and "\x00" not in name, "flat_fixed_source_name")
        bounded_pin(expected, 131072, name)
    bounded_pin(CFG["acquire_authority_pin"], 65536, "existing_acquire_authority")
    selected = CFG["install_authority"]
    need(type(selected) is dict and set(selected) == {"content", "pin"}
         and type(selected["content"]) is str, "approved_install_authority")
    auth_raw = selected["content"].encode("utf-8", errors="strict")
    bounded_pin(selected["pin"], 65536, "new_install_authority")
    need(pin(auth_raw) == selected["pin"], "whole_approved_authority_pin")
    auth = parse(auth_raw)
    template = documents["install_template"]
    mutable = {"approved", "ort_acquisition", "continuation_acquisition"}
    need(type(auth) is dict and set(auth) == set(template) and auth["approved"] is True
         and all(auth[k] == value for k, value in template.items() if k not in mutable),
         "exact_original_install_template_and_limits")
    prior_binding(auth["ort_acquisition"])
    need(set(auth["ort_acquisition"]) == set(template["ort_acquisition"])
         and all(auth["ort_acquisition"][key] == value
                 for key, value in template["ort_acquisition"].items() if key != "Root_review"),
         "same_fixed_ORT_identity_only_Root_review_completion")
    prior_binding(auth["continuation_acquisition"], continuation=True)
    return source_pins, documents["acquire_template"], auth, auth_raw

def source_and_acquire_snapshot(source_pins, after=False):
    target = INPUTS_AFTER if after else INPUTS_BEFORE
    need(names(FD[SOURCE_NAME]) == set(source_pins), "exact_source_directory_names")
    for name, expected in sorted(source_pins.items()):
        key = SOURCE_NAME + "/" + name
        raw, meta = read_file(FD[SOURCE_NAME], name, expected,
                             INPUTS_BEFORE[key]["metadata"] if after else None)
        target[key] = {"pin": expected, "metadata": meta}
    key = TRANSPORT_NAME + "/" + ACQUIRE_NAME
    raw, meta = read_file(FD[TRANSPORT_NAME], ACQUIRE_NAME, CFG["acquire_authority_pin"],
                         INPUTS_BEFORE[key]["metadata"] if after else None)
    target[key] = {"pin": CFG["acquire_authority_pin"], "metadata": meta}
    if after:
        need(INPUTS_AFTER == INPUTS_BEFORE, "whole_read_only_inputs_unchanged")
    return parse(raw)

def main():
    global INITIAL, TRANSPORT_BEFORE
    source_pins, acquire_template, install_auth, auth_raw = preflight()
    os.umask(0o077)
    parent = open_fd("ancestor0", "/", os.O_RDONLY | os.O_DIRECTORY)
    for number, part in enumerate(os.path.dirname(ROOT).strip("/").split("/"), 1):
        key = "parent" if number == 3 else "ancestor" + str(number)
        parent = open_fd(key, part, os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    s = metadata(directory=parent, name=os.path.basename(ROOT))
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), "existing_owned_root")
    root = open_fd("root", os.path.basename(ROOT), os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    need(stamp(metadata(fd=root)) == stamp(s), "opened_root_identity")
    INITIAL = top_inventory(root)
    need(len(INITIAL) <= 61 and not set(INITIAL) & (OUTPUTS | {RECEIPT}),
         "absent_install_output_environment_and_receipt")
    for name in (SOURCE_NAME, TRANSPORT_NAME):
        need(name in INITIAL, "existing_fixed_directory:" + name)
        fd = open_fd(name, name, os.O_RDONLY | os.O_DIRECTORY, directory=root)
        s = metadata(fd=fd)
        need(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700
             and stamp(s) == INITIAL[name], "owned_existing_directory:" + name)
    TRANSPORT_BEFORE = top_inventory(FD[TRANSPORT_NAME])
    need(len(TRANSPORT_BEFORE) <= 63 and ACQUIRE_NAME in TRANSPORT_BEFORE
         and AUTH_NAME not in TRANSPORT_BEFORE, "existing_acquire_and_absent_install_authority")
    acquire = source_and_acquire_snapshot(source_pins)
    need(type(acquire) is dict and set(acquire) == set(acquire_template)
         and acquire.get("approved") is True
         and all(acquire.get(k) == value for k, value in acquire_template.items()
                 if k not in {"approved", "ort_acquisition"}),
         "original_approved_acquire_authority")
    prior_binding(acquire["ort_acquisition"])
    need(install_auth["ort_acquisition"] == acquire["ort_acquisition"],
         "same_actual_ORT_binding_as_original_acquire")
    key = TRANSPORT_NAME + "/" + AUTH_NAME
    wanted = CFG["install_authority"]["pin"]
    write_new(FD[TRANSPORT_NAME], AUTH_NAME, auth_raw, key)
    raw, meta = read_file(FD[TRANSPORT_NAME], AUTH_NAME, wanted)
    need(raw == auth_raw, "first_complete_install_authority_readback")
    WRITES[key] = {"pin": wanted, "metadata": meta, "complete": True}
    source_and_acquire_snapshot(source_pins, after=True)
    raw, meta = read_file(FD[TRANSPORT_NAME], AUTH_NAME, wanted, WRITES[key]["metadata"])
    FINAL[key] = {"pin": wanted, "metadata": meta, "complete": True}
    need(raw == auth_raw and FINAL == WRITES, "second_complete_install_authority_readback")
    verify_existing()
    sync(FD[TRANSPORT_NAME])
    sync(root)
    need(not CLEANUP, "authority_writer_close_errors")

try:
    main()
except BaseException as error:
    remember(error)
finally:
    DEADLINE = START + 50
    for key in list(FD):
        if key not in ("root", "parent", SOURCE_NAME, TRANSPORT_NAME):
            close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("authority_writer_cleanup_errors"))

result = {"schema": "hepta.minilm.install-authority-materialization.v2",
          "complete": FIRST is None and len(WRITES) == 1 and FINAL == WRITES
                      and len(INPUTS_BEFORE) == 19 and INPUTS_AFTER == INPUTS_BEFORE and not CLEANUP,
          "root": ROOT, "authority": ROOT + "/" + TRANSPORT_NAME + "/" + AUTH_NAME,
          "config_pin": CONFIG_PIN, "source_publication": CFG.get("source_publication"),
          "approval_publication": CFG.get("approval_publication"), "source_freeze": FREEZE_PIN,
          "old_root_before": INITIAL, "old_root_after": AFTER,
          "old_transport_before": TRANSPORT_BEFORE, "old_transport_after": TRANSPORT_AFTER,
          "inputs_before": INPUTS_BEFORE, "inputs_after": INPUTS_AFTER,
          "new_files": WRITES, "final_readback": FINAL, "written_prefix": list(WRITE_PREFIX),
          "first_error": FIRST, "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "old_files_opened_for_write": 0, "source_writes": 0, "environment_writes": 0,
          "directories_created": 0, "network_calls": 0, "subprocesses": 0,
          "installer_calls": 0, "model_calls": 0}
receipt_pin, receipt_error, final_inventory_complete = None, None, False
try:
    need("root" in FD, "root_descriptor_for_receipt")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 65536, "bounded_authority_receipt")
    write_new(FD["root"], RECEIPT, raw, RECEIPT)
    returned, _ = read_file(FD["root"], RECEIPT, pin(raw))
    need(returned == raw, "whole_receipt_readback")
    receipt_pin = pin(raw)
    sync(FD["root"])
    if result["complete"]:
        verify_existing(include_receipt=True)
        final_inventory_complete = True
except BaseException as error:
    receipt_error = {"type": type(error).__name__, "message": str(error)[:2000]}
    remember(error)
finally:
    for key in list(FD):
        close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("late_authority_writer_close_error"))
ok = result["complete"] and final_inventory_complete and FIRST is None and not CLEANUP and receipt_error is None
summary = {"schema": "hepta.minilm.install-authority-summary.v2", "complete": ok,
           "receipt": ROOT + "/" + RECEIPT, "receipt_pin": receipt_pin,
           "first_error": FIRST, "receipt_error": receipt_error, "cleanup_errors": CLEANUP,
           "final_inventory_complete": final_inventory_complete, "IO": IO,
           "written_prefix": WRITE_PREFIX, "elapsed_seconds": time.monotonic() - START}
summary_raw = json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False)
need(len(summary_raw.encode("utf-8")) <= 65536, "bounded_final_summary")
print(summary_raw, flush=True)
sys.exit(0 if ok else 1)
