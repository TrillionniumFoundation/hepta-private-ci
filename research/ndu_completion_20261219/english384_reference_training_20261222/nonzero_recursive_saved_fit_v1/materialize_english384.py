"""Create-only English384 reference sources; no candidate execution.
Success requires original H0 plus final stdout and the pinned receipt. The receipt
precedes its own final close; any later close/error makes stdout/H fail.
"""
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat
import sys
import time

ROOT = "/dev/shm/ndu-english384-recursive-critic-282018167c22-v1"
PARENT = "/dev/shm"
LEAF = "ndu-english384-recursive-critic-282018167c22-v1"
SOURCE = ROOT + "/source_v1"
AUTH_NAME = "AUTH.critic.json"
RECEIPT_NAME = "MATERIALIZATION_RECEIPT.json"
BUNDLE_PIN = {"bytes":669753,"sha256":"7d23324c781cd25dc5784c9e58bebe5d75bd2976895f8b5f4ebfa52759bd5c73"}
FREEZE_PIN = {"bytes":3886,"sha256":"8c9f2094c5b40839f105c0e0afbe3b0cc896ea988727db54a19e8e1d71f68294"}
AUTH_TEMPLATE_PIN = {"bytes":8664,"sha256":"6de4c37c5a14683ba135474aa22ff6015111ff24c5b93589c60b945953a230ab"}
INPUT_CAP, READ_CAP, WRITE_CAP = 1 << 20, 4 << 20, 1 << 20
READ_CALL_CAP, WRITE_CALL_CAP, OPEN_CAP = 2048, 256, 512
FSYNC_CAP, STAT_CAP, LIST_CAP, LIVE_FD_CAP = 128, 4096, 128, 16
SOURCE_BYTES, SOURCE_COUNT, PY_COUNT = 618433, 27, 15
START = time.monotonic()
WORK_END, FINAL_END = START + 90, START + 110
IO = {"read_requested_bytes": 0, "read_returned_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0, "close_attempts": 0,
      "closes": 0, "fsyncs": 0, "stats": 0, "listings": 0, "peak_owned_fds": 0}
CLEANUP, LIVE, DIRS = [], {}, {}
STATE = {"schema": "hepta.english384.recursive-create-only-materialization.v1",
    "materialization_complete": False, "first_error": None, "errors": [],
    "bundle": BUNDLE_PIN, "freeze": FREEZE_PIN, "authority": None,
    "source_publication": None, "compile_only": [], "created": [],
    "root_before": None, "readbacks": {}, "source_files": SOURCE_COUNT,
    "source_bytes": SOURCE_BYTES, "candidate_exec": False, "candidate_import": False,
    "network": False, "subprocesses": 0, "models": 0, "fits": 0,
    "old13_replayed": False, "run_v1_created": False,
    "fractions_evidence_materialized": False, "scientific_readiness_certified": False,
    "receipt_is_not_sufficient_without_final_H_and_stdout": True}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def clock(deadline):
    need(time.monotonic() < deadline, "absolute_materialization_deadline")


def err(exc):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    if len(STATE["errors"]) < 64:
        STATE["errors"].append(row)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def hexval(value, width):
    return (type(value) is str and len(value) == width
            and set(value) <= set("0123456789abcdef") and value != "0" * width)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def stated(name, parent=None):
    need(IO["stats"] < STAT_CAP, "stat_cap")
    IO["stats"] += 1
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def absent(name, parent):
    try:
        stated(name, parent)
    except FileNotFoundError:
        return
    raise ValueError("create_only_target_already_exists:" + name)


def opened(name, flags, mode=0o600, parent=None):
    need(IO["opens"] < OPEN_CAP and len(LIVE) < LIVE_FD_CAP, "explicit_open_cap")
    IO["opens"] += 1
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=parent)
    need(fd not in LIVE, "unique_owned_descriptor")
    LIVE[fd] = str(name)
    IO["peak_owned_fds"] = max(IO["peak_owned_fds"], len(LIVE))
    return fd


def closed(fd, primary=None):
    if fd is None:
        return primary
    need(fd in LIVE, "only_once_owned_descriptor_close")
    label = LIVE.pop(fd)
    IO["close_attempts"] += 1
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"descriptor": label, "type": type(exc).__name__,
                        "message": str(exc)[:1000]})
        return primary if primary is not None else exc
    return primary


def synced(fd):
    need(IO["fsyncs"] < FSYNC_CAP, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)


def listed(fd):
    need(IO["listings"] < LIST_CAP, "directory_listing_cap")
    IO["listings"] += 1
    names = os.listdir(fd)
    need(len(names) <= 64 and len(set(names)) == len(names), "bounded_directory_entries")
    return sorted(names)


def ordinary_directory(fd, private=False):
    s = os.fstat(fd)
    need(stat.S_ISDIR(s.st_mode), "ordinary_open_directory")
    if private:
        need(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700,
             "owned_private_directory_mode")
    return stamp(s)


def ordinary_file(s, length):
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
         and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o600
         and s.st_size == length, "owned_mode600_single_link_regular_file")


def read_bytes(fd, amount, deadline):
    clock(deadline)
    need(0 < amount <= 65536 and IO["read_calls"] < READ_CALL_CAP
         and IO["read_requested_bytes"] + amount <= READ_CAP, "reserved_read_cap")
    IO["read_calls"] += 1
    IO["read_requested_bytes"] += amount
    raw = os.read(fd, amount)
    IO["read_returned_bytes"] += len(raw)
    return raw


def stdin_bytes():
    raw = bytearray()
    while True:
        part = read_bytes(0, min(65536, INPUT_CAP + 1 - len(raw)), WORK_END)
        raw.extend(part)
        need(len(raw) <= INPUT_CAP, "whole_stdin_cap")
        if not part:
            return bytes(raw)


def validate_extension_authority(slot):
    FILES = {"FRACTIONS_OBSERVATION.json": 2 << 20,
             "FRACTIONS_H_STATUS.json": 32768, "FRACTIONS_H_READ.json": 8 << 20}
    FIELDS = {"schema", "accepted_by_Root", "publication", "H", "inputs", "approved_files"}
    need(type(slot) is dict and set(slot) == FIELDS
         and slot["schema"] == "hepta.english384.approved-fractions-extension.v1"
         and slot["accepted_by_Root"] is True and hexval(slot["publication"], 40),
         "explicit_Root_extension_acceptance")
    h = slot["H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
         "complete", "durable", "terminal", "stdout_eof", "stderr_eof"}
         and type(h["job_id"]) is str and 1 <= len(h["job_id"]) <= 128
         and hexval(h["request_digest"], 64) and type(h["exit_code"]) is int
         and h["exit_code"] == 0 and all(h[k] is True for k in
             ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")),
         "original_extension_H0_complete")
    need(type(slot["inputs"]) is dict and set(slot["inputs"]) == set(FILES),
         "exact_three_original_extension_files")
    for name, cap in FILES.items():
        b = slot["inputs"][name]
        need(type(b) is dict and set(b) == {"bytes", "sha256"}
             and type(b["bytes"]) is int and 0 < b["bytes"] <= cap
             and hexval(b["sha256"], 64), "explicit_extension_input_pin:" + name)
    extra = slot["approved_files"]
    need(type(extra) is dict and 1 <= len(extra) <= 32,
         "bounded_explicit_extension_file_catalog")
    for path, b in extra.items():
        need(type(path) is str and path.startswith("/") and "\x00" not in path
             and len(path) <= 1024 and type(b) is dict and set(b) == {"bytes", "sha256"}
             and type(b["bytes"]) is int and 0 < b["bytes"] <= 64 << 20
             and hexval(b["sha256"], 64), "extension_file_identity")
    need(sum(b["bytes"] for b in extra.values()) <= 64 << 20,
         "extension_total_byte_cap")


def validate():
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
         and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
         and sys.executable == "/usr/bin/python3.14"
         and sys.version_info[:3] == (3, 14, 4) and sys.argv == ["-c"],
         "fixed_system_python314_isolated_code_entry")
    raw = stdin_bytes()
    STATE["stdin"] = pin(raw)
    item = decode(raw)
    need(type(item) is dict and set(item) == {"bundle_utf8", "authority"}
         and type(item["bundle_utf8"]) is str, "exact_stdin_fields")
    body = item["bundle_utf8"].encode("utf-8", errors="strict")
    need(pin(body) == BUNDLE_PIN, "whole_original_bundle_pin")
    bundle = decode(body)
    need(set(bundle) == {"schema", "source", "files", "freeze", "approved_authority",
         "output_must_remain_absent", "compile_only_before_first_write",
         "execute_or_import_compiled_code"}
         and bundle["schema"] == "hepta.english384.recursive-source-bundle.v1"
         and bundle["source"] == SOURCE
         and bundle["output_must_remain_absent"] == ROOT + "/run_v1"
         and bundle["approved_authority"] is None
         and bundle["execute_or_import_compiled_code"] is False
         and type(bundle["files"]) is list and len(bundle["files"]) == 26,
         "fixed_original_bundle_structure")
    f = bundle["freeze"]
    need(type(f) is dict and set(f) == {"name", "pin", "content"}
         and f["name"] == "SOURCE_FREEZE.json" and type(f["content"]) is str
         and same(f["pin"], FREEZE_PIN), "fixed_freeze_record")
    freeze_raw = f["content"].encode("utf-8", errors="strict")
    need(pin(freeze_raw) == FREEZE_PIN, "full_freeze_bytes")
    freeze = decode(freeze_raw)
    need(set(freeze) == {"schema", "source", "files"}
         and freeze["schema"] == "hepta.english384.recursive-source-freeze.v1"
         and freeze["source"] == SOURCE and type(freeze["files"]) is dict
         and len(freeze["files"]) == 26, "exact_freeze_map")
    files = {}
    for row in bundle["files"]:
        clock(WORK_END)
        need(type(row) is dict and set(row) == {"name", "blob_sha", "bytes", "sha256", "content"},
             "exact_bundle_member_fields")
        name = row["name"]
        need(type(name) is str and 1 <= len(name) <= 192 and "\\" not in name
             and not name.startswith("/") and all(x not in ("", ".", "..") for x in name.split("/"))
             and str(PurePosixPath(name)) == name and name not in files
             and hexval(row["blob_sha"], 40) and type(row["bytes"]) is int
             and 0 <= row["bytes"] <= 512 << 10 and hexval(row["sha256"], 64)
             and type(row["content"]) is str, "safe_unique_frozen_member")
        data = row["content"].encode("utf-8", errors="strict")
        expected = {"bytes": row["bytes"], "sha256": row["sha256"]}
        need(pin(data) == expected and same(freeze["files"].get(name), expected),
             "full_member_freeze_pin")
        if name.endswith(".json"):
            decode(data)
        files[name] = data
    need(set(files) == set(freeze["files"]) and "SOURCE_FREEZE.json" not in files,
         "exact_complete_frozen_member_set")
    files["SOURCE_FREEZE.json"] = freeze_raw
    need(len(files) == SOURCE_COUNT and sum(map(len, files.values())) == SOURCE_BYTES,
         "exact27_source_bytes")
    template_raw = files["AUTH.template.json"]
    need(pin(template_raw) == AUTH_TEMPLATE_PIN, "original_AUTH_template_pin")
    template = decode(template_raw)
    auth = item["authority"]
    need(type(auth) is dict and set(auth) == set(template)
         and auth["approved"] is True and hexval(auth["source_publication"], 40)
         and same(auth["source_freeze"], FREEZE_PIN)
         and type(auth["expires_at_ms"]) is int, "five_Root_authority_fields")
    validate_extension_authority(auth["fractions_extension"])
    now = time.time_ns() // 1000000
    need(now + 600000 < auth["expires_at_ms"] <= now + 86400000,
         "bounded_authority_validity")
    expected_auth = dict(template)
    for key in ("approved", "source_publication", "source_freeze", "expires_at_ms", "fractions_extension"):
        expected_auth[key] = auth[key]
    need(same(auth, expected_auth), "only_five_declared_authority_changes")
    auth_raw = canonical(auth)
    need(len(auth_raw) <= 65536, "authority_byte_cap")
    STATE["authority"] = pin(auth_raw)
    STATE["source_publication"] = auth["source_publication"]
    python_names = bundle["compile_only_before_first_write"]
    need(type(python_names) is list and len(python_names) == PY_COUNT
         and len(set(python_names)) == PY_COUNT
         and set(python_names) == {n for n in files if n.endswith(".py")},
         "exact15_compile_only_names")
    # All content/authority checks precede compilation, and every compile
    # precedes any mkdir/open-for-write. Compilation does not run imports.
    for name in python_names:
        clock(WORK_END)
        code = compile(files[name].decode("utf-8", errors="strict"),
                       SOURCE + "/" + name, "exec", dont_inherit=True, optimize=0)
        del code
        STATE["compile_only"].append({"name": name, "pin": pin(files[name]), "completed": True})
    need(len(STATE["compile_only"]) == PY_COUNT and not LIVE, "all_compile_only_before_files")
    return files, auth_raw


def open_parent():
    fd = None
    primary = None
    try:
        fd = opened("/", os.O_RDONLY | os.O_DIRECTORY)
        ordinary_directory(fd)
        for name in ("dev", "shm"):
            nxt = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent=fd)
            ordinary_directory(nxt)
            error = closed(fd)
            fd = nxt
            if error is not None:
                raise error
        need(stamp(stated(PARENT)) == stamp(os.fstat(fd)), "fixed_parent_fd_identity")
        return fd
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    raise primary


def new_directory(name, parent, label):
    clock(WORK_END)
    absent(name, parent)
    os.mkdir(name, mode=0o700, dir_fd=parent)
    STATE["created"].append({"kind": "directory", "path": label})
    synced(parent)
    fd = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent=parent)
    ordinary_directory(fd, True)
    need(not listed(fd), "new_directory_empty")
    DIRS[label] = fd
    return fd


def prepare_directories(files):
    cache = open_parent()
    DIRS["parent"] = cache
    try:
        before = stated(LEAF, cache)
    except FileNotFoundError:
        before = None
    if before is None:
        root = new_directory(LEAF, cache, "root")
        old = {}
    else:
        need(stat.S_ISDIR(before.st_mode) and before.st_uid == os.geteuid()
             and stat.S_IMODE(before.st_mode) == 0o700, "ordinary_existing_private_root")
        root = opened(LEAF, os.O_RDONLY | os.O_DIRECTORY, parent=cache)
        need(stamp(os.fstat(root)) == stamp(before), "existing_root_fd_identity")
        DIRS["root"] = root
        names = listed(root)
        need(len(names) <= 62, "preserved_root_entry_cap")
        old = {}
        for name in names:
            previous = stated(name, root)
            need(stat.S_ISREG(previous.st_mode) or stat.S_ISDIR(previous.st_mode),
                 "ordinary_preserved_root_entry")
            old[name] = stamp(previous)
    STATE["root_before"] = {"existed": before is not None, "members": old}
    for name in ("source_v1", "transport_v1", "run_v1"):
        absent(name, root)
    transport = new_directory("transport_v1", root, "transport")
    source = new_directory("source_v1", root, "")
    names = {""}
    for relative in files:
        path = PurePosixPath(relative).parent
        while str(path) != ".":
            names.add(str(path))
            path = path.parent
    need(names == {""}, "one_exact_flat_source_directory")
    for relative in sorted(names - {""}, key=lambda x: (x.count("/"), x)):
        path = PurePosixPath(relative)
        parent_key = "" if str(path.parent) == "." else str(path.parent)
        new_directory(path.name, DIRS[parent_key], relative)
    return source, transport


def write_file(parent, name, raw, label, deadline):
    clock(deadline)
    need(type(raw) is bytes and len(raw) <= 512 << 10
         and IO["write_bytes"] + len(raw) <= WRITE_CAP, "reserved_total_write_cap")
    absent(name, parent)
    row = {"kind": "file", "path": label, "intended": pin(raw),
           "creation_attempted": True, "created": False, "written": 0, "closed": False}
    STATE["created"].append(row)
    fd, primary, cursor = None, None, 0
    try:
        fd = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, parent=parent)
        row["created"] = True
        while cursor < len(raw):
            clock(deadline)
            need(IO["write_calls"] < WRITE_CALL_CAP, "write_call_cap")
            IO["write_calls"] += 1
            part = raw[cursor:cursor + 65536]
            n = os.write(fd, part)
            need(0 < n <= len(part), "bounded_write_progress")
            cursor += n
            row["written"] = cursor
            IO["write_bytes"] += n
        ordinary_file(os.fstat(fd), len(raw))
        synced(fd)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    row["closed"] = True
    synced(parent)


def read_file(parent, name, expected, deadline):
    clock(deadline)
    before = stated(name, parent)
    ordinary_file(before, expected["bytes"])
    fd, primary = None, None
    total, digest = 0, hashlib.sha256()
    try:
        fd = opened(name, os.O_RDONLY, parent=parent)
        need(stamp(os.fstat(fd)) == stamp(before), "read_open_identity")
        while True:
            amount = min(65536, before.st_size - total + 1)
            raw = read_bytes(fd, amount, deadline)
            total += len(raw)
            need(total <= before.st_size, "read_not_growing")
            if not raw:
                break
            digest.update(raw)
        actual = {"bytes": total, "sha256": digest.hexdigest()}
        need(actual == expected and stamp(os.fstat(fd)) == stamp(before),
             "full_readback_content_and_fd_metadata")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(stamp(stated(name, parent)) == stamp(before), "readback_path_metadata")
    return {"pin": actual, "metadata": stamp(before)}


def scan(files, auth_raw):
    clock(FINAL_END)
    root, transport = DIRS["root"], DIRS["transport"]
    need(stamp(stated(LEAF, DIRS["parent"])) == stamp(os.fstat(root)),
         "current_root_path_fd_identity")
    ordinary_directory(root, True)
    old = STATE["root_before"]["members"]
    need(set(listed(root)) == set(old) | {"source_v1", "transport_v1"},
         "preserved_old_root_exact_top_set")
    for name, saved in old.items():
        need(stamp(stated(name, root)) == saved, "old_root_member_metadata_unchanged")
    absent("run_v1", root)
    for name, key in (("source_v1", ""), ("transport_v1", "transport")):
        need(stamp(stated(name, root)) == stamp(os.fstat(DIRS[key])), "owned_top_directory_identity")
        ordinary_directory(DIRS[key], True)
    wanted = {"": set()}
    for relative in files:
        path = PurePosixPath(relative)
        key = "" if str(path.parent) == "." else str(path.parent)
        wanted[key].add(path.name)
    for key in wanted:
        if key:
            path = PurePosixPath(key)
            parent_key = "" if str(path.parent) == "." else str(path.parent)
            wanted[parent_key].add(path.name)
    for key in wanted:
        if key:
            path = PurePosixPath(key)
            parent_key = "" if str(path.parent) == "." else str(path.parent)
            need(stamp(stated(path.name, DIRS[parent_key])) == stamp(os.fstat(DIRS[key])),
                 "source_subdirectory_identity")
        ordinary_directory(DIRS[key], True)
        need(set(listed(DIRS[key])) == wanted[key], "exact_source_file_and_directory_set")
    need(listed(transport) == [AUTH_NAME], "transport_only_new_AUTH_before_receipt")
    result = {}
    for relative, raw in sorted(files.items()):
        path = PurePosixPath(relative)
        key = "" if str(path.parent) == "." else str(path.parent)
        result["source_v1/" + relative] = read_file(DIRS[key], path.name, pin(raw), FINAL_END)
    result["transport_v1/" + AUTH_NAME] = read_file(transport, AUTH_NAME, pin(auth_raw), FINAL_END)
    need(len(result) == 28, "all27_sources_plus_AUTH_read")
    return result


def close_others(keep):
    for fd in list(LIVE):
        if fd not in keep:
            e = closed(fd)
            if e is not None:
                err(e)


def main():
    success, receipt_pin = False, None
    previous_umask = None
    try:
        files, auth_raw = validate()
        previous_umask = os.umask(0o077)
        prepare_directories(files)
        for relative, raw in sorted(files.items()):
            path = PurePosixPath(relative)
            key = "" if str(path.parent) == "." else str(path.parent)
            write_file(DIRS[key], path.name, raw, SOURCE + "/" + relative, WORK_END)
        write_file(DIRS["transport"], AUTH_NAME, auth_raw,
                   ROOT + "/transport_v1/" + AUTH_NAME, WORK_END)
        STATE["readbacks"]["first"] = scan(files, auth_raw)
        STATE["readbacks"]["second"] = scan(files, auth_raw)
        need(STATE["readbacks"]["first"] == STATE["readbacks"]["second"],
             "two_full_stable_passes")
        need(not CLEANUP, "no_source_or_AUTH_close_error")
        success = True
    except BaseException as exc:
        err(exc)
    finally:
        # Close all source/read descriptors before constructing the receipt.
        keep = {DIRS[k] for k in ("root", "transport") if k in DIRS and DIRS[k] in LIVE}
        close_others(keep)
        success = success and STATE["first_error"] is None and not CLEANUP
        STATE["materialization_complete"] = success
        STATE["cleanup_errors_before_receipt"] = list(CLEANUP)
        STATE["io_before_receipt"] = dict(IO)
        STATE["elapsed_seconds_before_receipt"] = time.monotonic() - START
        if DIRS.get("transport") in LIVE:
            try:
                clock(FINAL_END)
                raw = canonical(STATE)
                need(len(raw) <= 65536, "bounded_receipt_bytes")
                receipt_pin = pin(raw)
                write_file(DIRS["transport"], RECEIPT_NAME, raw,
                           ROOT + "/transport_v1/" + RECEIPT_NAME, FINAL_END)
                receipt = read_file(DIRS["transport"], RECEIPT_NAME, receipt_pin, FINAL_END)
                need(receipt["pin"] == receipt_pin, "complete_receipt_readback")
                if success:
                    need(set(listed(DIRS["transport"])) == {AUTH_NAME, RECEIPT_NAME},
                         "final_exact_transport_set")
                    absent("run_v1", DIRS["root"])
            except BaseException as exc:
                err(exc)
                success = False
        else:
            success = False
        close_others(set())
        if previous_umask is not None:
            try:
                os.umask(previous_umask)
            except BaseException as exc:
                CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
                err(exc)
        success = (success and STATE["first_error"] is None and not CLEANUP and not LIVE
                   and IO["opens"] == IO["closes"])
        try:
            clock(FINAL_END)
        except BaseException as exc:
            err(exc)
            success = False
        summary = {"schema": "hepta.english384.recursive-materialization-summary.v1",
            "passed": success, "materialization_complete": success,
            "first_error": STATE["first_error"], "cleanup_errors": CLEANUP,
            "receipt": receipt_pin, "receipt_path": ROOT + "/transport_v1/" + RECEIPT_NAME,
            "authority": STATE["authority"], "source_freeze": FREEZE_PIN,
            "source_files": SOURCE_COUNT, "source_bytes": SOURCE_BYTES,
            "compile_only_completed": len(STATE["compile_only"]),
            "two_readback_passes_equal": (len(STATE["readbacks"]) == 2
                and STATE["readbacks"].get("first") == STATE["readbacks"].get("second")),
            "io_after_all_close": dict(IO), "run_v1_created": False,
            "elapsed_seconds": time.monotonic() - START,
            "candidate_execution": False, "model": False, "fit": False}
        # A failed stdout write is an uncaught process failure, never H0.
        print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False),
              flush=True)
    return 0 if success else 1


raise SystemExit(main())
