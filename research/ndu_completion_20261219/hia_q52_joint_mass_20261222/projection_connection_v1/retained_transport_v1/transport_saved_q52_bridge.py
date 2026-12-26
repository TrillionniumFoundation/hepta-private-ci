"""Read-only 17 saved Q52 bridge outputs -> bounded create-only streaming tar/gzip.
No application import, model, fit, subprocess, deletion or science rerun.
Original H closure, application quality and transport success remain distinct.
"""
import gzip
import hashlib
import json
import os
import stat
import sys
import tarfile
import time
import zlib

ROOT = "/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1"
LEAF = "ndu-q52-projection-hia-282018167c22-v1"
INPUT = ROOT + "/run_v1"
OUTPUT_NAME = "retained_transport_v1"
OUTPUT = ROOT + "/" + OUTPUT_NAME
MANIFEST_NAME = "MANIFEST.json"
MANIFEST_PIN = {"bytes": 3700, "sha256": "c47ada5d2eb977cf3aeda0e360e6a0a654c20a017e3812ab8ea40a834f493704"}
SCIENCE_SOURCE = "f8cb944bfd7ab3d63b00652407281935a36c6422"
TERMINAL_SOURCE = "44d0868670fc72e60115245077822a18f31d27ef"
SCIENCE_H = "1a2b45b6229-d253-34ec9"
SCIENCE_DIGEST = "9876eb30723bd1940e72d43340ef72c32a57037fc66c39f7fc98de6e105318c2"
RUN_DIRS = ("build_inputs", "commands", "compiled", "execution_artifacts", "tmp")
MEMBER_NAMES = (
    "ADAPTER.json",
    "COMPARISON.json",
    "RESULT.json",
    "build_inputs/libq52_four_mass.so",
    "commands/connect24.argv.json",
    "commands/connect24.receipt.json",
    "commands/connect24.stderr.bin",
    "commands/connect24.stdin.bin",
    "commands/connect24.stdout.bin",
    "commands/rustc_q52_connection.argv.json",
    "commands/rustc_q52_connection.receipt.json",
    "commands/rustc_q52_connection.stderr.bin",
    "commands/rustc_q52_connection.stdin.bin",
    "commands/rustc_q52_connection.stdout.bin",
    "compiled/q52_connection",
    "execution_artifacts/q52_connection",
)
PYTHON_PIN = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
LIMITS = dict(H_seconds=120,
    work_seconds=100,
    final_seconds=115,
    memory_bytes=536870912,
    cpu_percent=100,
    stdin_bytes=16384,
    originals_bytes=9976411,
    original_files=17,
    member_bytes=8388608,
    original_manifest_bytes=3700,
    tar_part_bytes=16777216,
    gzip_part_bytes=12582912,
    parts=1,
    gzip_total_bytes=12582912,
    read_requested_bytes=134217728,
    read_calls=4096,
    write_bytes=16777216,
    write_calls=4096,
    opens=512,
    stats=1024,
    listings=64,
    live_fds=16,
    fsyncs=16,
    gzip_feed_calls=256,
    inflate_calls=1024,
    inflated_bytes=16777216,
    map_bytes=262144,
    result_bytes=262144,
    manifest_bytes=65536)
START = time.monotonic()
WORK, FINAL = START + LIMITS["work_seconds"], START + LIMITS["final_seconds"]
IO = dict(read_calls=0, read_requested_bytes=0, read_returned_bytes=0,
    write_calls=0, write_bytes=0, opens=0, close_attempts=0, closes=0,
    stats=0, listings=0, fsyncs=0, peak_owned_fds=0,
    gzip_feed_calls=0, gzip_feed_bytes=0, gzip_open_attempts=0,
    gzip_close_attempts=0, gzip_close_returns=0,
    inflate_calls=0, inflated_bytes=0)
LIVE, DIRS, CLEANUP, CREATED, ORIGINALS, PARTS = {}, {}, [], {}, [], []
STATE = dict(schema="hepta.q52-bridge.saved-transport-result.v1",
    passed=False, first_error=None, errors=[], stage="bootstrap",
    original_H=None, original_source_publication=SCIENCE_SOURCE,
    original_terminal_publication=TERMINAL_SOURCE,
    original_manifest=None, original_directories_before=None,
    original_directories_after=None, original_files_unchanged=False,
    original_quality_reassessed=False, model_calls=0, fit_calls=0,
    Owner_calls=0, compiler_calls=0, adapter_calls=0, FFI_calls=0,
    projection_calls=0, subprocesses=0, network=0, deletes=0,
    transport_root_created=False, runtime=None, input_stdin=None)
CONFIG = None
GZIP_TOTAL = 0


def need(ok, why):
    if not ok:
        raise ValueError(why)


def clock(deadline):
    need(time.monotonic() < deadline, "transport_absolute_deadline")


def fail(exc, stage):
    row = dict(stage=stage, type=type(exc).__name__, message=str(exc)[:2000])
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    if len(STATE["errors"]) < 64:
        STATE["errors"].append(row)


def unique(items):
    out = {}
    for key, value in items:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def hexval(value, width):
    return type(value) is str and len(value) == width and set(value) <= set("0123456789abcdef")


def expected_pin(value, cap):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= cap
         and hexval(value["sha256"], 64), "bounded_complete_file_pin")


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def stated(name, parent=None):
    need(IO["stats"] < LIMITS["stats"], "explicit_path_stat_cap")
    IO["stats"] += 1
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def opened(name, flags, parent=None):
    clock(FINAL)
    need(IO["opens"] < LIMITS["opens"] and len(LIVE) < LIMITS["live_fds"], "owned_open_cap")
    IO["opens"] += 1
    fd = os.open(name, flags | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    need(fd not in LIVE, "unique_owned_fd")
    LIVE[fd] = str(name)
    IO["peak_owned_fds"] = max(IO["peak_owned_fds"], len(LIVE))
    return fd


def close(fd, primary=None):
    if fd is None:
        return primary
    need(fd in LIVE, "owned_close_once")
    label = LIVE.pop(fd)
    IO["close_attempts"] += 1
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append(dict(name=label, type=type(exc).__name__, message=str(exc)[:1000]))
        return primary if primary is not None else exc
    return primary


def sync(fd):
    need(IO["fsyncs"] < LIMITS["fsyncs"], "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)


def names(fd, cap):
    clock(FINAL)
    need(IO["listings"] < LIMITS["listings"], "directory_listing_cap")
    IO["listings"] += 1
    result = os.listdir(fd)
    need(len(result) <= cap and len(result) == len(set(result)), "bounded_directory_entries")
    return sorted(result)


def absent(name, parent):
    try:
        stated(name, parent)
    except FileNotFoundError:
        return
    raise ValueError("create_only_target_exists:" + name)


def ordinary(fd):
    need(stat.S_ISDIR(os.fstat(fd).st_mode), "ordinary_directory_fd")


def read_chunk(fd, request, deadline):
    clock(deadline)
    need(0 < request <= 1048576 and IO["read_calls"] < LIMITS["read_calls"]
         and IO["read_requested_bytes"] + request <= LIMITS["read_requested_bytes"],
         "reserved_requested_read_cap")
    IO["read_calls"] += 1
    IO["read_requested_bytes"] += request
    raw = os.read(fd, request)
    IO["read_returned_bytes"] += len(raw)
    return raw


def read_file(parent, name, expected, deadline, keep=False, consume=None, expected_metadata=None):
    clock(deadline)
    before = stated(name, parent)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == expected["bytes"], "exact_single_link_original")
    if expected_metadata is not None:
        need(same(stamp(before), expected_metadata), "original_manifest_metadata_before_read")
    fd, primary, total = None, None, 0
    digest, crc, pieces = hashlib.sha256(), 0, []
    try:
        fd = opened(name, os.O_RDONLY, parent)
        need(stamp(os.fstat(fd)) == stamp(before), "held_original_identity")
        while True:
            raw = read_chunk(fd, min(1048576, before.st_size-total+1), deadline)
            total += len(raw)
            need(total <= before.st_size, "original_not_growing")
            if not raw:
                break
            digest.update(raw)
            crc = zlib.crc32(raw, crc)
            if keep:
                pieces.append(raw)
            if consume is not None:
                consume(raw)
        actual = dict(bytes=total, sha256=digest.hexdigest())
        need(actual == expected and stamp(os.fstat(fd)) == stamp(before),
             "whole_original_bytes_and_open_metadata")
    except BaseException as exc:
        primary = exc
    primary = close(fd, primary)
    if primary is not None:
        raise primary
    need(stamp(stated(name, parent)) == stamp(before), "original_path_metadata_after_close")
    observed = dict(pin=actual, metadata=stamp(before), crc32=crc & 0xffffffff)
    return (observed, b"".join(pieces)) if keep else observed


def stdin_config():
    need(sys.executable == "/usr/bin/python3.14" and sys.version_info[:3] == (3, 14, 4)
         and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and __debug__ and sys.flags.optimize == 0 and len(sys.argv) == 2
         and sys.argv[0] == "-c" and hexval(sys.argv[1], 64), "fixed_isolated_entry")
    buf = bytearray()
    while True:
        raw = read_chunk(0, min(65536, LIMITS["stdin_bytes"]+1-len(buf)), WORK)
        buf.extend(raw)
        need(len(buf) <= LIMITS["stdin_bytes"], "bounded_whole_stdin")
        if not raw:
            break
    raw = bytes(buf)
    STATE["input_stdin"] = pin(raw)
    need(STATE["input_stdin"]["sha256"] == sys.argv[1], "exact_request_config_SHA")
    c = decode(raw)
    need(type(c) is dict and set(c) == {"schema", "approved", "transport_source_publication",
         "original_source_publication", "original_terminal_publication", "original_H",
         "output_manifest", "limits"}
         and c["schema"] == "hepta.q52-bridge.saved-transport-authority.v1"
         and c["approved"] is True and hexval(c["transport_source_publication"], 40)
         and c["original_source_publication"] == SCIENCE_SOURCE
         and c["original_terminal_publication"] == TERMINAL_SOURCE and same(c["limits"], LIMITS),
         "fixed_transport_authority")
    h = c["original_H"]
    need(type(h) is dict and set(h) == {"host", "id", "request_digest", "exit_code",
         "complete", "durable", "terminal", "stdout_eof", "stderr_eof",
         "cancelled", "timed_out", "terminal_reviewed"}
         and h["host"] == "rog" and h["id"] == SCIENCE_H
         and h["request_digest"] == SCIENCE_DIGEST and type(h["exit_code"]) is int
         and h["exit_code"] == 0 and all(h[k] is True for k in
           ("complete", "durable", "terminal", "stdout_eof", "stderr_eof", "terminal_reviewed"))
         and h["cancelled"] is h["timed_out"] is False, "Root_reviewed_original_terminal_H0")
    expected_pin(c["output_manifest"], LIMITS["original_manifest_bytes"])
    need(same(c["output_manifest"], MANIFEST_PIN), "fixed_original_manifest_whole_pin")
    STATE["original_H"] = h
    return c


def open_root_path():
    fd = opened("/", os.O_RDONLY | os.O_DIRECTORY)
    ordinary(fd)
    for name in ("home", "qian-qi", ".cache", LEAF):
        before = stated(name, fd)
        need(stat.S_ISDIR(before.st_mode), "ordinary_fixed_root_component")
        nxt = opened(name, os.O_RDONLY | os.O_DIRECTORY, fd)
        ordinary(nxt)
        need(stamp(os.fstat(nxt)) == stamp(before), "root_component_path_fd_identity")
        primary = close(fd)
        fd = nxt
        if primary is not None:
            raise primary
    return fd


def open_child(parent, name):
    need(type(name) is str and "/" not in name and name not in ("", ".", ".."),
         "one_fixed_directory_component")
    before = stated(name, parent)
    need(stat.S_ISDIR(before.st_mode), "ordinary_fixed_child_directory")
    child = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent)
    ordinary(child)
    need(stamp(os.fstat(child)) == stamp(before), "child_directory_path_fd_identity")
    return child


def open_originals():
    fd = open_root_path()
    DIRS["root"] = fd
    absent(OUTPUT_NAME, fd)
    old = {}
    for name in names(fd, 16):
        st = stated(name, fd)
        need(stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode),
             "ordinary_preserved_root_entry")
        old[name] = stamp(st)
    STATE["old_root_members"] = old
    DIRS["run"] = open_child(fd, "run_v1")
    for name in RUN_DIRS:
        DIRS[name] = open_child(DIRS["run"], name)


def expected_directory_names():
    wanted = {"run": set(RUN_DIRS) | {MANIFEST_NAME}}
    wanted.update({name: set() for name in RUN_DIRS})
    for name in MEMBER_NAMES:
        pieces = name.split("/")
        if len(pieces) == 1:
            wanted["run"].add(pieces[0])
        else:
            need(len(pieces) == 2 and pieces[0] in RUN_DIRS, "fixed_member_components")
            wanted[pieces[0]].add(pieces[1])
    return wanted


def directory_snapshot():
    wanted, out = expected_directory_names(), {}
    for key in ("run",) + RUN_DIRS:
        parent = DIRS["root"] if key == "run" else DIRS["run"]
        name = "run_v1" if key == "run" else key
        need(stamp(stated(name, parent)) == stamp(os.fstat(DIRS[key])),
             "original_directory_component_path_fd")
        current = names(DIRS[key], 16)
        need(set(current) == wanted[key], "complete_fixed_original_directory_set:" + key)
        for entry in current:
            st = stated(entry, DIRS[key])
            is_dir = key == "run" and entry in RUN_DIRS
            need(stat.S_ISDIR(st.st_mode) if is_dir else stat.S_ISREG(st.st_mode),
                 "original_entry_type_without_symlink")
        out[key] = dict(metadata=stamp(os.fstat(DIRS[key])), names=current)
    return out


def read_original(row, deadline, consume=None):
    return read_file(DIRS[row["namespace"]], row["basename"], row["pin"], deadline,
                     consume=consume, expected_metadata=row["manifest_metadata"])


def validate_manifest():
    observed, raw = read_file(DIRS["run"], MANIFEST_NAME, MANIFEST_PIN, WORK, True)
    mf = decode(raw)
    need(type(mf) is dict and set(mf) == {"schema", "members",
         "H_terminal_and_all_members_required", "result_passed_before_manifest"}
         and mf["schema"] == "hepta.q52-connect.output-manifest.v1"
         and mf["H_terminal_and_all_members_required"] is True
         and mf["result_passed_before_manifest"] is True
         and type(mf["members"]) is dict and set(mf["members"]) == set(MEMBER_NAMES),
         "complete_original_bridge_manifest_schema")
    members = {}
    for name in MEMBER_NAMES:
        item = mf["members"][name]
        need(type(item) is dict and set(item) == {"pin", "metadata"},
             "original_manifest_member_schema")
        expected_pin(item["pin"], LIMITS["member_bytes"])
        meta = item["metadata"]
        need(type(meta) is list and len(meta) == 9 and
             all(type(x) is int and x >= 0 for x in meta) and
             stat.S_ISREG(meta[2]) and meta[5] == 1 and meta[6] == item["pin"]["bytes"],
             "exact_original_integer_metadata")
        members[name] = item
    need(sum(r["pin"]["bytes"] for r in members.values()) == 9972711,
         "exact_sixteen_original_member_bytes")
    members[MANIFEST_NAME] = dict(pin=MANIFEST_PIN, metadata=observed["metadata"])
    before = directory_snapshot()
    STATE["original_directories_before"] = before
    STATE["original_manifest"] = observed
    need(len(members) == LIMITS["original_files"] and
         sum(r["pin"]["bytes"] for r in members.values()) == LIMITS["originals_bytes"],
         "exact_seventeen_originals_and_total_bytes")
    for index, name in enumerate(sorted(members)):
        pieces = name.split("/")
        namespace, basename = ("run", pieces[0]) if len(pieces) == 1 else tuple(pieces)
        item = members[name]
        ORIGINALS.append(dict(logical_name="run_v1/" + name, namespace=namespace,
            basename=basename, pin=item["pin"], manifest_metadata=item["metadata"],
            tar_name=f"members/{index:04d}.bin", before=None, compression_read=None, after=None))
    need(not CREATED and not STATE["transport_root_created"], "no_writes_before_manifest_admission")


def plan_parts():
    def total(entries):
        return ((entries + 1024 + 10239) // 10240) * 10240
    groups, current, size = [], [], 0
    for row in ORIGINALS:
        entry = 512 + ((row["pin"]["bytes"]+511)//512)*512
        if current and total(size+entry) > LIMITS["tar_part_bytes"]:
            groups.append((current, total(size)))
            current, size = [], 0
        need(total(entry) <= LIMITS["tar_part_bytes"], "single_member_tar_fits")
        row["header_offset"] = size
        row["data_offset"] = size + 512
        current.append(row)
        size += entry
    if current:
        groups.append((current, total(size)))
    need(1 <= len(groups) <= LIMITS["parts"], "bounded_tar_partition")
    for i, (rows, count) in enumerate(groups):
        for row in rows:
            row["part"] = f"ORIGINALS_{i:04d}.tar.gz"
        PARTS.append(dict(name=f"ORIGINALS_{i:04d}.tar.gz",
            expected_tar_bytes=count, members=[r["logical_name"] for r in rows],
            created=False, complete=False, gzip_pin=None, tar_pin=None, tar_crc32=None,
            gzip_metadata=None, verification=None))
    return groups


def preserve_root():
    checked, primary = None, None
    try:
        checked = open_root_path()
        need(stamp(os.fstat(checked)) == stamp(os.fstat(DIRS["root"])), "same_fixed_root_path_fd")
    except BaseException as exc:
        primary = exc
    primary = close(checked, primary)
    if primary is not None:
        raise primary
    old = STATE["old_root_members"]
    wanted = set(old) | ({OUTPUT_NAME} if STATE["transport_root_created"] else set())
    need(set(names(DIRS["root"], 17)) == wanted, "only_one_new_transport_root_entry")
    for name, before in old.items():
        need(stamp(stated(name, DIRS["root"])) == before, "original_root_member_metadata_unchanged")


def create_transport():
    preserve_root()
    clock(WORK)
    max_tar = sum(p["expected_tar_bytes"] for p in PARTS)
    reserve = min(LIMITS["gzip_total_bytes"], max_tar + len(PARTS)*1048576)
    reserve += LIMITS["map_bytes"] + LIMITS["result_bytes"] + LIMITS["manifest_bytes"]
    v = os.fstatvfs(DIRS["root"])
    free = v.f_bavail * v.f_frsize
    STATE["space_before"] = dict(available=free, transport_write_reservation=reserve,
                                extra_margin=16777216)
    need(free >= reserve + 16777216, "separate_transport_capacity_reservation")
    absent(OUTPUT_NAME, DIRS["root"])
    os.mkdir(OUTPUT_NAME, mode=0o700, dir_fd=DIRS["root"])
    STATE["transport_root_created"] = True
    sync(DIRS["root"])
    fd = opened(OUTPUT_NAME, os.O_RDONLY | os.O_DIRECTORY, DIRS["root"])
    DIRS["out"] = fd
    ordinary(fd)
    need(stat.S_IMODE(os.fstat(fd).st_mode) == 0o700 and not names(fd, 16),
         "new_owned_empty_transport_directory")
    STATE["transport_identity"] = stamp(os.fstat(fd))[:6]


def output_write(fd, raw, row, deadline):
    need(type(raw) is bytes, "byte_only_output")
    cursor = 0
    while cursor < len(raw):
        clock(deadline)
        need(IO["write_calls"] < LIMITS["write_calls"]
             and IO["write_bytes"] + len(raw)-cursor <= LIMITS["write_bytes"],
             "reserved_transport_write_cap")
        IO["write_calls"] += 1
        count = os.write(fd, raw[cursor:cursor+1048576])
        need(0 < count <= min(1048576, len(raw)-cursor), "write_progress")
        part = raw[cursor:cursor+count]
        row["_hash"].update(part)
        cursor += count
        row["written"] += count
        IO["write_bytes"] += count


class Sink:
    def __init__(self, fd, row):
        self.fd, self.row = fd, row
    def write(self, raw):
        global GZIP_TOTAL
