"""Read-only saved English384 outputs -> bounded create-only streaming tar/gzip.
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

ROOT = "/dev/shm/ndu-english384-recursive-critic-282018167c22-v1"
LEAF = "ndu-english384-recursive-critic-282018167c22-v1"
INPUT = ROOT + "/run_v1"
OUTPUT_NAME = "retained_transport_v1"
OUTPUT = ROOT + "/" + OUTPUT_NAME
MANIFEST_NAME = "OUTPUT_MANIFEST.json"
SCIENCE_SOURCE = "295902dd0e74fdb19553b3284f036203509a1cc4"
SCIENCE_H = "1a2b4dae320-d253-36acf"
SCIENCE_DIGEST = "e6cafaa90e561d0ea3317d7688188439290d86e133ff05c246a4b6a025143ab1"
AUX = ("AUTH.critic.json", "MATERIALIZATION_RECEIPT.json")
PYTHON_PIN = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
LIMITS = dict(H_seconds=180, work_seconds=140, final_seconds=170,
    memory_bytes=536870912, cpu_percent=100, stdin_bytes=65536,
    originals_bytes=268435456, original_files=4096, member_bytes=16777216,
    original_manifest_bytes=2097152, auxiliary_each_bytes=65536,
    tar_part_bytes=50331648, gzip_part_bytes=51380224, parts=9,
    gzip_total_bytes=285212672, read_requested_bytes=2147483648,
    read_calls=32768, write_bytes=301989888, write_calls=32768,
    opens=16384, stats=100000, listings=32, live_fds=16, fsyncs=64,
    gzip_feed_calls=20000, inflate_calls=32768, inflated_bytes=285212672,
    map_bytes=8388608, result_bytes=4194304, manifest_bytes=65536)
START = time.monotonic()
WORK, FINAL = START + LIMITS["work_seconds"], START + LIMITS["final_seconds"]
IO = dict(read_calls=0, read_requested_bytes=0, read_returned_bytes=0,
    write_calls=0, write_bytes=0, opens=0, close_attempts=0, closes=0,
    stats=0, listings=0, fsyncs=0, peak_owned_fds=0,
    gzip_feed_calls=0, gzip_feed_bytes=0, gzip_open_attempts=0,
    gzip_close_attempts=0, gzip_close_returns=0,
    inflate_calls=0, inflated_bytes=0)
LIVE, DIRS, CLEANUP, CREATED, ORIGINALS, PARTS = {}, {}, [], {}, [], []
STATE = dict(schema="hepta.english384.saved-transport-result.v1",
    passed=False, first_error=None, errors=[], stage="bootstrap",
    original_H=None, original_source_publication=SCIENCE_SOURCE,
    original_manifest=None, original_directories_before=None,
    original_directories_after=None, original_files_unchanged=False,
    original_quality_reassessed=False, model_calls=0, fit_calls=0,
    Owner_calls=0, subprocesses=0, network=0, deletes=0,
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


def read_file(parent, name, expected, deadline, keep=False, consume=None):
    clock(deadline)
    before = stated(name, parent)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == expected["bytes"], "exact_single_link_original")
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
         "original_source_publication", "original_H", "output_manifest", "auxiliary", "limits"}
         and c["schema"] == "hepta.english384.saved-transport-authority.v1"
         and c["approved"] is True and hexval(c["transport_source_publication"], 40)
         and c["original_source_publication"] == SCIENCE_SOURCE and same(c["limits"], LIMITS),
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
    need(type(c["auxiliary"]) is dict and set(c["auxiliary"]) == set(AUX),
         "two_fixed_original_retention_files")
    for value in c["auxiliary"].values():
        expected_pin(value, LIMITS["auxiliary_each_bytes"])
    STATE["original_H"] = h
    return c


def open_originals():
    fd = opened("/", os.O_RDONLY | os.O_DIRECTORY)
    ordinary(fd)
    for name in ("dev", "shm", LEAF):
        nxt = opened(name, os.O_RDONLY | os.O_DIRECTORY, fd)
        ordinary(nxt)
        primary = close(fd)
        fd = nxt
        if primary is not None:
            raise primary
    DIRS["root"] = fd
    need(stamp(stated(ROOT)) == stamp(os.fstat(fd)), "fixed_root_path_fd")
    absent(OUTPUT_NAME, fd)
    old = {}
    for name in names(fd, 16):
        st = stated(name, fd)
        need(stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode),
             "ordinary_preserved_root_entry")
        old[name] = stamp(st)
    STATE["old_root_members"] = old
    for name, key in (("run_v1", "run"), ("transport_v1", "aux")):
        child = opened(name, os.O_RDONLY | os.O_DIRECTORY, fd)
        DIRS[key] = child
        ordinary(child)
        need(stamp(stated(name, fd)) == stamp(os.fstat(child)), "original_directory_fd")


def directory_snapshot():
    for name, key in (("run_v1", "run"), ("transport_v1", "aux")):
        need(stamp(stated(name, DIRS["root"])) == stamp(os.fstat(DIRS[key])),
             "original_directory_path_fd")
    return dict(run=stamp(os.fstat(DIRS["run"])), auxiliary=stamp(os.fstat(DIRS["aux"])),
                run_names=names(DIRS["run"], LIMITS["original_files"]))


def validate_manifest():
    observed, raw = read_file(DIRS["run"], MANIFEST_NAME, CONFIG["output_manifest"], WORK, True)
    mf = decode(raw)
    need(type(mf) is dict and set(mf) == {"schema", "members", "incomplete_names",
         "unobserved_names", "result_requires_terminal_H0_and_stdout"}
         and mf["schema"] == "hepta.english384.recursive-outputs.v1"
         and mf["incomplete_names"] == [] and mf["unobserved_names"] == []
         and mf["result_requires_terminal_H0_and_stdout"] is True
         and type(mf["members"]) is dict and "RESULT.json" in mf["members"]
         and MANIFEST_NAME not in mf["members"], "complete_original_manifest_schema")
    members = dict(mf["members"])
    members[MANIFEST_NAME] = CONFIG["output_manifest"]
    need(1 <= len(members) <= LIMITS["original_files"], "bounded_manifest_member_count")
    for name, p in members.items():
        need(type(name) is str and 1 <= len(name) <= 120 and ".." not in name
             and set(name) <= set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"),
             "original_flat_member_name")
        expected_pin(p, LIMITS["member_bytes"])
    before = directory_snapshot()
    need(set(before["run_names"]) == set(members), "entire_original_run_matches_manifest")
    STATE["original_directories_before"] = before
    STATE["original_manifest"] = observed
    records = [(f"run_v1/{name}", "run", name, p) for name, p in members.items()]
    records += [(f"transport_v1/{name}", "aux", name, CONFIG["auxiliary"][name]) for name in AUX]
    need(len(records) <= LIMITS["original_files"] and
         sum(r[3]["bytes"] for r in records) <= LIMITS["originals_bytes"],
         "all_retained_originals_in_total_count_and_byte_caps")
    for index, (logical, namespace, name, p) in enumerate(sorted(records)):
        ORIGINALS.append(dict(logical_name=logical, namespace=namespace, basename=name, pin=p,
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
    need(stamp(stated(ROOT)) == stamp(os.fstat(DIRS["root"])), "same_root_path_fd")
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
        raw = bytes(raw)
        need(self.row["written"] + len(raw) <= self.row["compressed_cap"]
             and GZIP_TOTAL + len(raw) <= LIMITS["gzip_total_bytes"], "compressed_byte_caps")
        before = self.row["written"]
        try:
            output_write(self.fd, raw, self.row, WORK)
        finally:
            GZIP_TOTAL += self.row["written"] - before
        return len(raw)
    def flush(self):
        pass


def make_header(row):
    info = tarfile.TarInfo(row["tar_name"])
    info.size, info.mode = row["pin"]["bytes"], 0o600
    info.uid = info.gid = info.mtime = 0
    info.uname = info.gname = ""
    raw = info.tobuf(format=tarfile.USTAR_FORMAT, encoding="ascii", errors="strict")
    need(len(raw) == 512, "one_fixed_USTAR_header")
    return raw


def make_part(part, members):
    name = part["name"]
    need(name not in CREATED, "one_output_attempt")
    row = dict(name=name, created=False, complete=False, written=0, pin=None,
               metadata=None, compressed_cap=min(LIMITS["gzip_part_bytes"],
                   part["expected_tar_bytes"]+1048576), _hash=hashlib.sha256())
    CREATED[name] = row
    fd, gz, primary = None, None, None
    digest, crc, total = hashlib.sha256(), 0, 0
    def feed(raw):
        nonlocal crc, total
        clock(WORK)
        need(IO["gzip_feed_calls"] < LIMITS["gzip_feed_calls"]
             and total + len(raw) <= part["expected_tar_bytes"], "tar_feed_cap")
        IO["gzip_feed_calls"] += 1
        IO["gzip_feed_bytes"] += len(raw)
        need(gz.write(raw) == len(raw), "complete_gzip_feed")
        total += len(raw)
        digest.update(raw)
        crc = zlib.crc32(raw, crc)
    try:
        absent(name, DIRS["out"])
        fd = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, DIRS["out"])
        row["created"] = part["created"] = True
        IO["gzip_open_attempts"] += 1
        gz = gzip.GzipFile(filename="", fileobj=Sink(fd, row), mode="wb",
                           compresslevel=6, mtime=0)
        for member in members:
            need(total == member["header_offset"], "fixed_tar_header_offset")
            feed(make_header(member))
            observed = read_file(DIRS[member["namespace"]], member["basename"],
                                 member["pin"], WORK, consume=feed)
            member["compression_read"] = observed
            need(same(observed, member["before"]), "compression_reads_same_original")
            padding = (-member["pin"]["bytes"]) % 512
            if padding:
                feed(b"\0" * padding)
        feed(b"\0" * (part["expected_tar_bytes"]-total))
        need(total == part["expected_tar_bytes"], "exact_planned_tar_size")
    except BaseException as exc:
        primary = exc
