"""Create this one common-clock source tree and authority; no scientific execution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/dev/shm/ndu-english384-common-clock-joint-282018167c22-v1")
SOURCE, TRANSPORT = ROOT / "source_v1", ROOT / "transport_v1"
AUTH_NAME, RECEIPT = "AUTH.common_clock.json", "MATERIALIZATION_RECEIPT.json"
OLD = Path("/dev/shm/ndu-english384-recursive-critic-282018167c22-v1/transport_v1")
BUNDLE_PIN = {"bytes":746963,"sha256":"5a5a4e8683a269e044a478f1dd7f6455161b07b9dd4f18216384e39632b0bc67"}
FREEZE_PIN = {"bytes":5185,"sha256":"abe56598c20e2741ed9a6c50d8f8bdd35179075fcec36e9a3176709517ade6bb"}
NATIVE_COUNT, NATIVE_BYTES, PYTHON_COUNT = 36, 692230, 23
STDIN_CAP, READ_CAP, WRITE_CAP, RECEIPT_CAP = 1 << 20, 8 << 20, 2 << 20, 65536
START = time.monotonic()
WORK, FINAL = START + 90, START + 110
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsyncs=0)
CLEANUP, CREATED = [], {}
REPORT = {"schema": "hepta.english384.common-clock-materialization.v1",
    "passed": False, "first_error": None, "late_error": None, "errors": [],
    "source": str(SOURCE), "transport": str(TRANSPORT), "run_created": False,
    "compile_only": [], "old_sidecars_before": {}, "old_sidecars_after": {},
    "scan1": {}, "scan2": {}, "network": 0, "subprocess": 0, "candidate_import": 0,
    "candidate_execute": 0, "model": 0, "fit": 0, "cleanup": CLEANUP}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def clock(deadline):
    need(time.monotonic() < deadline, "materialization_absolute_deadline")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"

def note(exc, late=False):
    item = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if REPORT["first_error"] is None:
        REPORT["first_error"] = item
    if late and REPORT["late_error"] is None:
        REPORT["late_error"] = item
    if len(REPORT["errors"]) < 32:
        REPORT["errors"].append(item)

def hex64(x):
    return type(x) is str and len(x) == 64 and set(x) <= set("0123456789abcdef")

def opened(path, flags, mode=0o600, dir_fd=None):
    need(IO["opens"] < 256, "explicit_open_cap")
    IO["opens"] += 1
    return os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=dir_fd)

def closed(fd, primary):
    if fd is None:
        return primary
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        if primary is None:
            primary = exc
    return primary

def fsynced(fd):
    need(IO["fsyncs"] < 128, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)

def read_fd(fd, size, deadline):
    chunks, count = [], 0
    while True:
        clock(deadline)
        ask = min(65536, size - count + 1)
        need(ask > 0 and IO["read_calls"] < 1024 and
             IO["read_requested_bytes"] + ask <= READ_CAP, "read_request_cap")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(fd, ask)
        IO["read_returned_bytes"] += len(raw)
        count += len(raw)
        need(count <= size, "no_read_growth")
        if not raw:
            break
        chunks.append(raw)
    need(count == size, "full_read_to_EOF")
    return b"".join(chunks)

def read_regular(path, expected, deadline, require_mode=False):
    clock(deadline)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not any(p.is_symlink() for p in (path, *path.parents)), "canonical_no_symlink")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.getuid() and before.st_size == expected["bytes"]
         and before.st_size <= 1 << 20, "owned_single_link_bounded_regular")
    if require_mode:
        need(stat.S_IMODE(before.st_mode) == 0o600, "file_mode600")
    fd, primary, raw = None, None, None
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(path, os.O_RDONLY)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_read_identity")
        raw = read_fd(fd, before.st_size, deadline)
        need(pin(raw) == expected and stamp(os.fstat(fd)) == stamp(before)
             and stamp(path.lstat()) == stamp(before), "full_pin_and_metadata_stable")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_read_close")
    return raw, {"pin": pin(raw), "metadata": stamp(before)}

def write_new(directory_fd, directory, name, raw, deadline):
    clock(deadline)
    path = directory / name
    key = str(path.relative_to(ROOT))
    need(key not in CREATED and type(raw) is bytes
         and IO["write_bytes"] + len(raw) <= WRITE_CAP, "whole_create_only_write_cap")
    row = {"intended": pin(raw), "created": False, "complete": False}
    CREATED[key] = row
    fd, primary, pos = None, None, 0
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, dir_fd=directory_fd)
        row["created"] = True
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o600
             and st.st_nlink == 1 and st.st_uid == os.getuid(), "created_mode_owner_link")
        while pos < len(raw):
            clock(deadline)
            need(IO["write_calls"] < 1024, "write_call_cap")
            IO["write_calls"] += 1
            n = os.write(fd, raw[pos:pos+65536])
            need(0 < n <= min(65536, len(raw)-pos), "write_progress")
            pos += n
            IO["write_bytes"] += n
        fsynced(fd)
        after = os.fstat(fd)
        need(after.st_size == len(raw) and stamp(path.lstat()) == stamp(after),
             "written_path_identity")
        row["write_metadata"] = stamp(after)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_write_close")
    row["complete"] = True
    return row

def directory_set(path, wanted):
    st = path.lstat()
    need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o700
         and st.st_uid == os.getuid() and not path.is_symlink(), "directory_mode700")
    got = set(os.listdir(path))
    need(got == set(wanted) and len(got) <= 64, "exact_declared_directory_set")
    return stamp(st)

def scan(expected, deadline, receipt=False):
    directory_set(ROOT, ("source_v1", "transport_v1"))
    directory_set(SOURCE, expected["source_v1"])
    transport_names = set(expected["transport_v1"])
    if receipt:
        transport_names.add(RECEIPT)
    directory_set(TRANSPORT, transport_names)
    need(not os.path.lexists(ROOT / "run_v1"), "run_remains_absent")
    out = {}
    for group, values in expected.items():
        for name, expected_pin in values.items():
            _, out[group + "/" + name] = read_regular(
                ROOT / group / name, expected_pin, deadline, True)
    need(len(out) == NATIVE_COUNT + 4, "exact36source_AUTH_three_sidecars")
    return out

def read_stdin():
    need(len(sys.argv) == 3 and sys.argv[1] == "--config-sha" and hex64(sys.argv[2]),
         "one_explicit_whole_stdin_digest")
    chunks, size = [], 0
    while True:
        clock(WORK)
        ask = min(65536, STDIN_CAP - size + 1)
        need(ask > 0 and IO["read_calls"] < 1024
             and IO["read_requested_bytes"] + ask <= READ_CAP, "stdin_read_budget")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(0, ask)
        IO["read_returned_bytes"] += len(raw)
        size += len(raw)
        need(size <= STDIN_CAP, "bounded_stdin")
        if not raw:
            break
        chunks.append(raw)
    raw = b"".join(chunks)
    need(pin(raw)["sha256"] == sys.argv[2], "whole_stdin_SHA256")
    REPORT["config_pin"] = pin(raw)
    return decode(raw)

def admit(config):
    need(type(config) is dict and set(config) == {"bundle_utf8", "authority"},
         "fixed_config_fields")
    need(type(config["bundle_utf8"]) is str, "whole_bundle_string")
    raw = config["bundle_utf8"].encode("utf-8")
    need(pin(raw) == BUNDLE_PIN, "exact_new_bundle")
    bundle = decode(raw)
    need(set(bundle) == {"schema", "root", "source", "files"}
         and bundle["schema"] == "hepta.english384.common-clock-source-bundle.v1"
         and bundle["root"] == str(ROOT) and bundle["source"] == str(SOURCE)
         and type(bundle["files"]) is list and len(bundle["files"]) == NATIVE_COUNT,
         "exact36_native_bundle_schema")
    payload, pins = {}, {}
    alphabet = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")
    for row in bundle["files"]:
        need(type(row) is dict and set(row) == {"name", "bytes", "sha256", "content"},
             "whole_source_row")
        name = row["name"]
        need(type(name) is str and 1 <= len(name) <= 120 and set(name) <= alphabet
             and not name.startswith(".") and ".." not in name and name not in payload,
             "unique_flat_native_name")
        need(type(row["content"]) is str and type(row["bytes"]) is int
             and 0 < row["bytes"] <= 512 << 10 and hex64(row["sha256"]), "bounded_source_pin")
        body = row["content"].encode("utf-8")
        expected = {"bytes": row["bytes"], "sha256": row["sha256"]}
        need(pin(body) == expected, "every_source_full_pin:" + name)
        payload[name], pins[name] = body, expected
        if name.endswith(".json"):
            decode(body)
    need(sum(len(v) for v in payload.values()) == NATIVE_BYTES
         and pins.get("SOURCE_FREEZE.json") == FREEZE_PIN, "native_bytes_and_freeze")
    freeze = decode(payload["SOURCE_FREEZE.json"])
    expected = dict(pins)
    del expected["SOURCE_FREEZE.json"]
    need(freeze == {"schema": "hepta.english384.common-clock-source-freeze.v1",
         "source": str(SOURCE), "files": expected}, "exact_freeze_members")
    template, authority = decode(payload["AUTH.template.json"]), config["authority"]
    need(type(authority) is dict and set(authority) == set(template), "exact_AUTH_fields")
    commit, expires = authority["source_publication"], authority["expires_at_ms"]
    need(type(commit) is str and len(commit) == 40
         and set(commit) <= set("0123456789abcdef"), "Root_actual_source_publication")
    now = time.time_ns() // 1000000
    need(type(expires) is int and now + 600000 < expires <= now + 86400000,
         "bounded_future_AUTH_expiry")
    allowed = dict(template)
    allowed.update(approved=True, source_publication=commit,
                   source_freeze=FREEZE_PIN, expires_at_ms=expires)
    need(authority == allowed and authority["root"] == str(ROOT)
         and authority["source"] == str(SOURCE) and authority["output"] == str(ROOT/"run_v1"),
         "only_four_Root_AUTH_slots")
    auth_raw = canonical(authority)
    need(len(auth_raw) <= 16384, "authority_byte_cap")
    REPORT.update(bundle_pin=BUNDLE_PIN, freeze_pin=FREEZE_PIN, authority_pin=pin(auth_raw),
                  source_publication=commit, native_files=NATIVE_COUNT, native_bytes=NATIVE_BYTES)
    # Compile ALL candidates before any new directory or payload creation.
    for name, body in payload.items():
        if name.endswith(".py"):
            clock(WORK)
            code = compile(body, str(SOURCE/name), "exec", dont_inherit=True, optimize=0)
            del code
            REPORT["compile_only"].append(name)
    need(len(REPORT["compile_only"]) == PYTHON_COUNT, "all23_compile_only_no_exec")
    return payload, pins, authority, auth_raw

def main():
    root_fd = source_fd = transport_fd = None
    made, expected, sidecar_pins, sidecar_raws = False, None, {}, {}
    primary = None
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1,
             "isolated_unoptimized_no_bytecode")
        need(sys.executable == "/usr/bin/python3.14", "materializer_observed_interpreter")
        config = read_stdin()
        payload, source_pins, authority, auth_raw = admit(config)
        need(ROOT.parent.resolve(strict=True) == ROOT.parent
             and not any(p.is_symlink() for p in (ROOT.parent, *ROOT.parent.parents))
             and not os.path.lexists(ROOT), "new_canonical_root_only")
        sidecar_pins = authority["fractions_extension"]["inputs"]
        need(set(sidecar_pins) == {"FRACTIONS_OBSERVATION.json", "FRACTIONS_H_STATUS.json",
                                  "FRACTIONS_H_READ.json"}, "three_exact_accepted_sidecars")
        for name, binding in sidecar_pins.items():
            sidecar_raws[name], REPORT["old_sidecars_before"][name] = read_regular(OLD/name, binding, WORK)
        need(sum(len(x) for x in sidecar_raws.values()) == 594228, "full_original_sidecar_bytes")
        space = os.statvfs(ROOT.parent)
        REPORT["initial_free_bytes"] = space.f_bavail * space.f_frsize
        need(REPORT["initial_free_bytes"] >= (2 << 30) + (256 << 20) + WRITE_CAP,
             "science_floor_plus_science_headroom_plus_materialization_headroom")
        os.umask(0o077)
        os.mkdir(ROOT, 0o700)
        made = True
        root_fd = opened(ROOT, os.O_RDONLY | os.O_DIRECTORY)
        need(stat.S_IMODE(os.fstat(root_fd).st_mode) == 0o700, "created_root700")
        os.mkdir("source_v1", 0o700, dir_fd=root_fd)
        os.mkdir("transport_v1", 0o700, dir_fd=root_fd)
        source_fd = opened("source_v1", os.O_RDONLY | os.O_DIRECTORY, dir_fd=root_fd)
        transport_fd = opened("transport_v1", os.O_RDONLY | os.O_DIRECTORY, dir_fd=root_fd)
        for name in sorted(payload):
            write_new(source_fd, SOURCE, name, payload[name], WORK)
        write_new(transport_fd, TRANSPORT, AUTH_NAME, auth_raw, WORK)
        for name in sorted(sidecar_raws):
            write_new(transport_fd, TRANSPORT, name, sidecar_raws[name], WORK)
        fsynced(source_fd)
        fsynced(transport_fd)
        fsynced(root_fd)
        expected = {"source_v1": source_pins,
                    "transport_v1": {AUTH_NAME: pin(auth_raw), **sidecar_pins}}
        REPORT["scan1"] = scan(expected, WORK)
        REPORT["scan2"] = scan(expected, WORK)
        need(REPORT["scan1"] == REPORT["scan2"] and len(CREATED) == NATIVE_COUNT + 4
             and all(x["complete"] for x in CREATED.values()), "two_full_40_file_readbacks")
    except BaseException as exc:
        primary = exc
        note(exc)
    finally:
        for fd in (source_fd, transport_fd, root_fd):
            primary = closed(fd, primary)
        if primary is not None and REPORT["first_error"] is None:
            note(primary)
        for name, first in REPORT["old_sidecars_before"].items():
            try:
                _, last = read_regular(OLD/name, sidecar_pins[name], FINAL)
                REPORT["old_sidecars_after"][name] = last
                need(last == first, "old_sidecar_full_identity_unchanged")
            except BaseException as exc:
                note(exc, True)
    success = (REPORT["first_error"] is None and not CLEANUP and expected is not None
               and REPORT["scan1"] == REPORT["scan2"] and len(REPORT["scan2"]) == NATIVE_COUNT + 4
               and REPORT["old_sidecars_before"] == REPORT["old_sidecars_after"]
               and len(REPORT["old_sidecars_before"]) == 3 and IO["opens"] == IO["closes"])
    receipt_pin = None
    if made and TRANSPORT.is_dir() and not TRANSPORT.is_symlink():
        fd, terminal_primary = None, None
        try:
            REPORT["passed"] = success
            REPORT["created_prefix"] = dict(CREATED)
            REPORT["io_before_receipt"] = dict(IO)
            REPORT["elapsed_before_receipt"] = time.monotonic() - START
            body = canonical(REPORT)
            need(len(body) <= RECEIPT_CAP, "receipt_size")
            fd = opened(TRANSPORT, os.O_RDONLY | os.O_DIRECTORY)
            write_new(fd, TRANSPORT, RECEIPT, body, FINAL)
            fsynced(fd)
            receipt_pin = pin(body)
            _, first = read_regular(TRANSPORT/RECEIPT, receipt_pin, FINAL, True)
            _, last = read_regular(TRANSPORT/RECEIPT, receipt_pin, FINAL, True)
            need(first == last, "receipt_two_full_reads")
            if success:
                directory_set(ROOT, ("source_v1", "transport_v1"))
                directory_set(SOURCE, expected["source_v1"])
                directory_set(TRANSPORT, set(expected["transport_v1"]) | {RECEIPT})
                need(not os.path.lexists(ROOT/"run_v1"), "final_run_absence")
                free = os.statvfs(ROOT)
                need(free.f_bavail * free.f_frsize >= (2 << 30) + (256 << 20),
                     "final_science_headroom_observation_not_reservation")
        except BaseException as exc:
            terminal_primary = exc
            note(exc, True)
            success = False
        terminal_primary = closed(fd, terminal_primary)
        if terminal_primary is not None:
            note(terminal_primary, True)
            success = False
    else:
        success = False
    try:
        clock(FINAL)
        need(not CLEANUP and IO["opens"] == IO["closes"], "all_final_fds_closed")
    except BaseException as exc:
        note(exc, True)
        success = False
    print(json.dumps({"schema": "hepta.english384.common-clock-materialization-summary.v1",
        "passed": success, "first_error": REPORT["first_error"], "late_error": REPORT["late_error"],
        "receipt": receipt_pin, "native_files": NATIVE_COUNT, "compile_only": len(REPORT["compile_only"]),
        "complete_created": sum(x["complete"] for x in CREATED.values()), "run_created": False,
        "io": IO, "cleanup": CLEANUP, "elapsed_seconds": time.monotonic()-START,
        "candidate_execute": 0, "forward": 0, "fit": 0}, sort_keys=True,
        separators=(",", ":"), allow_nan=False), flush=True)
    return 0 if success else 1

if __name__ == "__main__":
    raise SystemExit(main())
