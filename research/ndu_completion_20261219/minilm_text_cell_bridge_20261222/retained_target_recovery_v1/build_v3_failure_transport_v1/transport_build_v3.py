"""Read-only transport of the seven fixed original build_run_v3 outputs."""
import base64, gzip, hashlib, json, os, stat, sys, time, zlib

ROOT = "/home/qian-qi/.cache/ndu-mm384-split-282018-v2"
SOURCE_NAME = "build_run_v3"
OUTPUT_NAME = "build_run_v3_transport_v1"
CAP = 16 << 20
START = time.monotonic()
WORK, FINAL = START + 90, START + 110
FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
DIRFLAGS = FLAGS | os.O_DIRECTORY
HISTORY = {"host": "desktop", "job_id": "1a2b70b4503-d253-3cdb1",
    "request_digest": "7bc10b46d619fac0cd3af042a58763f9bc61a8e495df1a67d527860bdbb556c6",
    "original_exit_code": 1, "transport_does_not_reexecute_original": True}
SPECS = {
"MANIFEST.json": (1376, "9f79f25cfa8f20fb3a76c9700545bec87fee54ceff92f583c6c21f0e474dc196",
 (2050,54472278,33152,1000,1000,1,1376,1798369003125662964,1798369003125662964)),
"RESULT.json": (7846626, "0b8828dc8c20ce268564c417ee6881fdcd9873997b9e743e4756783ec3848205",
 (2050,54472277,33152,1000,1000,1,7846626,1798369002985941073,1798369002985941073)),
"commands/cargo_worker_host_lib.argv.json": (478, "b7faad73af0cb53086d6d432bffcc900f35eb02ddd4f1b8ef50d86a86a65e4ff",
 (2050,54406459,33152,1000,1000,1,478,1798367481603416598,1798367481603416598)),
"commands/cargo_worker_host_lib.receipt.json": (4885, "ac25efe841ca90664826c8c2cdd34826c107e5552342c5bc6d73d4dd1a13e2bd",
 (2050,54472276,33152,1000,1000,1,4885,1798368980196762013,1798368980196762013)),
"commands/cargo_worker_host_lib.stderr.bin": (35213, "88585f5680d5813a1106985b25e96df9daeeeec28d93a8f6c08bee4462952dbd",
 (2050,54406463,33152,1000,1000,1,35213,1798368980180140480,1798368980180140480)),
"commands/cargo_worker_host_lib.stdin.bin": (0, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
 (2050,54406461,33152,1000,1000,1,0,1798367481607337667,1798367481607337667)),
"commands/cargo_worker_host_lib.stdout.bin": (1284644, "8314337227b784b1dfb81e962fd329f0a96aee47e20f6b9efc80c630c7b61d90",
 (2050,54406462,33152,1000,1000,1,1284644,1798368980033146145,1798368980033146145))}
IO = {"open_attempts": 0, "opens": 0, "close_attempts": 0, "closes": 0,
      "read_calls": 0, "requested_bytes": 0,
      "returned_bytes": 0, "write_calls": 0, "write_requested": 0,
      "written_bytes": 0, "fsync_attempts": 0, "fsyncs": 0, "peak_live_fds": 0,
      "scandir_opens": 0, "scandir_closes": 0}
LIVE, CHAIN, CLEANUP, WRITES = {}, [], [], {}
STATE = {"schema": "hepta.minilm.build-v3-seven-originals-transport.v1",
    "complete": False, "first_error": None, "cleanup_errors": CLEANUP,
    "original_H": HISTORY, "originals_before": {}, "originals_after": {},
    "directory_before": {}, "directory_after": {}, "written": WRITES,
    "science_calls": 0, "Owner_calls": 0, "compiler_calls": 0}
root_fd = source_fd = command_fd = output_fd = None

def need(ok, label):
    if not ok:
        raise ValueError(label)

def tick(deadline):
    need(time.monotonic() < deadline, "transport_deadline")

def stamp(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def pairs(items):
    out = {}
    for k, v in items:
        need(k not in out, "duplicate_JSON_key")
        out[k] = v
    return out

def fail(scope, exc):
    item = {"scope": scope, "type": type(exc).__name__, "message": str(exc)[:2000]}
    if STATE["first_error"] is None:
        STATE["first_error"] = item

def opened(path, flags, parent=None, mode=0o600):
    need(IO["open_attempts"] < 128 and len(LIVE) < 16, "open_budget")
    IO["open_attempts"] += 1
    fd = os.open(path, flags, mode, dir_fd=parent)
    LIVE[fd] = str(path)
    IO["opens"] += 1
    IO["peak_live_fds"] = max(IO["peak_live_fds"], len(LIVE))
    return fd

def closed(fd):
    if fd is None or fd not in LIVE:
        return
    name = LIVE.pop(fd)
    IO["close_attempts"] += 1
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"scope": "close", "path": name, "error": str(exc)[:2000]})

def sync(fd):
    need(IO["fsync_attempts"] < 32, "fsync_budget")
    IO["fsync_attempts"] += 1
    os.fsync(fd)
    IO["fsyncs"] += 1

def directory(name, parent):
    fd = opened(name, DIRFLAGS, parent)
    now = os.fstat(fd)
    need(stat.S_ISDIR(now.st_mode), "directory_type")
    named = os.stat(name, dir_fd=parent, follow_symlinks=False)
    need((named.st_dev,named.st_ino) == (now.st_dev,now.st_ino), "directory_named_identity")
    CHAIN.append((parent,name,fd,(now.st_dev,now.st_ino)))
    return fd

def rejoin():
    for parent, name, fd, identity in CHAIN:
        named, held = os.stat(name, dir_fd=parent, follow_symlinks=False), os.fstat(fd)
        need(stat.S_ISDIR(named.st_mode) and
             (named.st_dev,named.st_ino) == (held.st_dev,held.st_ino) == identity,
             "directory_parent_name_rejoin")

def read_fd(fd, n, deadline):
    chunks, remaining = [], n
    while remaining:
        tick(deadline)
        want = min(65536, remaining)
        need(IO["read_calls"] < 32768 and IO["requested_bytes"] + want <= 64 << 20, "read_budget")
        IO["read_calls"] += 1
        IO["requested_bytes"] += want
        data = os.read(fd, want)
        IO["returned_bytes"] += len(data)
        need(bool(data), "early_EOF")
        chunks.append(data)
        remaining -= len(data)
    need(IO["read_calls"] < 32768 and IO["requested_bytes"] + 1 <= 64 << 20, "EOF_budget")
    IO["read_calls"] += 1
    IO["requested_bytes"] += 1
    tail = os.read(fd, 1)
    IO["returned_bytes"] += len(tail)
    need(tail == b"", "exact_EOF")
    return b"".join(chunks)

def original(name, deadline):
    n, sha, expected = SPECS[name]
    parent, leaf = (command_fd, name.split("/")[1]) if "/" in name else (source_fd, name)
    before = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
    need(stamp(before) == expected and stat.S_ISREG(before.st_mode), "original_named_metadata:" + name)
    fd = opened(leaf, FLAGS, parent)
    try:
        need(stamp(os.fstat(fd)) == expected, "original_open_metadata:" + name)
        raw = read_fd(fd, n, deadline)
        after = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        need(stamp(os.fstat(fd)) == stamp(after) == expected, "original_after_metadata:" + name)
        need(pin(raw) == {"bytes": n, "sha256": sha}, "original_whole_SHA:" + name)
    finally:
        closed(fd)
    need(not CLEANUP, "original_close_failed")
    return raw, {"pin": pin(raw), "metadata_decimals": [str(x) for x in expected]}

def put(name, raw, cap, deadline):
    tick(deadline)
    need("/" not in name and name not in WRITES and len(raw) <= cap, "new_output_contract")
    row = {"complete": False, "requested_pin": pin(raw), "written_bytes": 0}
    WRITES[name] = row
    fd = opened(name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC, output_fd)
    try:
        view = memoryview(raw)
        while row["written_bytes"] < len(raw):
            tick(deadline)
            piece = view[row["written_bytes"]:row["written_bytes"]+65536]
            need(IO["write_calls"] < 8192 and IO["write_requested"] + len(piece) <= 20 << 20, "write_budget")
            IO["write_calls"] += 1
            IO["write_requested"] += len(piece)
            count = os.write(fd, piece)
            need(count > 0, "short_write_zero")
            row["written_bytes"] += count
            IO["written_bytes"] += count
        sync(fd)
    finally:
        closed(fd)
    sync(output_fd)
    rd = opened(name, FLAGS, output_fd)
    try:
        before = stamp(os.fstat(rd))
        need(stat.S_ISREG(before[2]) and before[5] == 1 and before[6] == len(raw), "output_regular_single")
        check = read_fd(rd, len(raw), deadline)
        need(check == raw and stamp(os.fstat(rd)) == before and
             stamp(os.stat(name, dir_fd=output_fd, follow_symlinks=False)) == before, "output_full_readback")
    finally:
        closed(rd)
    row.update(complete=True, pin=pin(raw), metadata_decimals=[str(x) for x in before])

try:
    need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_control_flags")
    cfg_raw = sys.stdin.buffer.read(16385)
    need(len(cfg_raw) <= 16384, "stdin_cap")
    cfg = json.loads(cfg_raw, object_pairs_hook=pairs)
    need(type(cfg) is dict and set(cfg) == {"schema","approved","source_publication"} and
         cfg["schema"] == "hepta.minilm.build-v3-seven-originals-transport-config.v1" and
         cfg["approved"] is True and type(cfg["source_publication"]) is str and
         len(cfg["source_publication"]) == 40 and cfg["source_publication"] != "0"*40 and
         all(c in "0123456789abcdef" for c in cfg["source_publication"]), "Root_approved_config")
    STATE["config_pin"], STATE["source_publication"] = pin(cfg_raw), cfg["source_publication"]
    parent = opened("/", DIRFLAGS)
    for part in ROOT.split("/")[1:]:
        parent = directory(part, parent)
    root_fd = parent
    source_fd = directory(SOURCE_NAME, root_fd)
    command_fd = directory("commands", source_fd)
    STATE["directory_before"] = {SOURCE_NAME: [str(x) for x in stamp(os.fstat(source_fd))],
                                 "commands": [str(x) for x in stamp(os.fstat(command_fd))]}
    for name, (_, _, expected) in SPECS.items():
        parent, leaf = (command_fd,name.split("/")[1]) if "/" in name else (source_fd,name)
        need(stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False)) == expected, "all_initial_metadata")
    os.mkdir(OUTPUT_NAME, 0o700, dir_fd=root_fd)
    output_fd = directory(OUTPUT_NAME, root_fd)
    sync(root_fd)
    payloads = {}
    for name in sorted(SPECS):
        raw, row = original(name, WORK)
        STATE["originals_before"][name] = row
        payloads[name] = dict(row, encoding="base64", content=base64.b64encode(raw).decode("ascii"))
    need(sum(v[0] for v in SPECS.values()) == 9173222, "fixed_seven_total")
    recorded = json.loads(base64.b64decode(payloads["MANIFEST.json"]["content"]), object_pairs_hook=pairs)
    need(set(recorded) == set(SPECS)-{"MANIFEST.json"}, "original_manifest_member_set")
    for name, row in recorded.items():
        n, sha, meta = SPECS[name]
        need(row == {"pin":{"bytes":n,"sha256":sha},"metadata":list(meta)}, "original_manifest_member_identity")
    decoded = encode({"schema":"hepta.original-seven-file-lossless-container.v1",
        "source_root":ROOT+"/"+SOURCE_NAME,"original_H":HISTORY,"files":payloads})
    need(len(decoded) <= CAP, "decoded_16MiB_cap")
    tick(WORK)
    compressed = gzip.compress(decoded, compresslevel=6, mtime=0)
    need(len(compressed) <= CAP, "gzip_16MiB_cap")
    un = zlib.decompressobj(31)
    check = un.decompress(compressed, CAP+1)
    need(check == decoded and un.eof and not un.unused_data and not un.unconsumed_tail, "single_gzip_roundtrip")
    STATE["decoded_pin"], STATE["gzip_pin"] = pin(decoded), pin(compressed)
    put("ORIGINAL_OUTPUTS.json.gz", compressed, CAP, WORK)
    mapping = {"schema":"hepta.original-seven-file-transport-map.v1","original_H":HISTORY,
        "originals":STATE["originals_before"],"original_bytes":9173222,
        "decoded_pin":pin(decoded),"gzip_pin":pin(compressed),
        "gzip_CRC32_hex":format(zlib.crc32(decoded)&0xffffffff,"08x"),
        "gzip_ISIZE":len(decoded),"metadata_format":"decimal strings; original JSON bytes are base64 unchanged"}
    put("MAPPING.json", encode(mapping), 65536, WORK)
except BaseException as exc:
    fail("transport", exc)
finally:
    if source_fd is not None and command_fd is not None:
        for name in sorted(SPECS):
            try:
                _, row = original(name, FINAL)
                STATE["originals_after"][name] = row
            except BaseException as exc:
                fail("after:" + name, exc)
        try:
            STATE["directory_after"] = {SOURCE_NAME:[str(x) for x in stamp(os.fstat(source_fd))],
                                        "commands":[str(x) for x in stamp(os.fstat(command_fd))]}
            rejoin()
            need(STATE["originals_before"] == STATE["originals_after"] and
                 len(STATE["originals_after"]) == 7 and
                 STATE["directory_before"] == STATE["directory_after"], "all_originals_unchanged")
        except BaseException as exc:
            fail("final_input_identity", exc)
    if output_fd is not None:
        try:
            STATE["complete"] = STATE["first_error"] is None and not CLEANUP
            STATE["io_before_result"] = dict(IO)
            put("RESULT.json", encode(STATE), 131072, FINAL)
            mf = {k:{"pin":v["pin"],"metadata_decimals":v["metadata_decimals"]}
                  for k,v in WRITES.items() if v["complete"]}
            put("MANIFEST.json", encode(mf), 65536, FINAL)
            names = []
            with os.scandir(output_fd) as iterator:
                IO["scandir_opens"] += 1
                for item in iterator:
                    need(len(names) < 5, "output_entry_cap")
                    names.append(item.name)
            IO["scandir_closes"] += 1
            need(set(names) == set(WRITES), "new_directory_exact_outputs")
            rejoin()
            sync(output_fd)
        except BaseException as exc:
            fail("final_output", exc)
            try:
                put("FAILURE.json", encode(STATE), 131072, FINAL)
            except BaseException as later:
                CLEANUP.append({"scope":"failure_record","error":str(later)[:2000]})
    for fd in list(LIVE)[::-1]:
        closed(fd)
ok = (STATE["first_error"] is None and not CLEANUP and IO["opens"] == IO["closes"]
      and IO["scandir_opens"] == IO["scandir_closes"])
summary = {"schema":"hepta.original-seven-transport-summary.v1","complete":ok,
    "output_root":ROOT+"/"+OUTPUT_NAME,"original_files":len(STATE["originals_before"]),
    "original_bytes":9173222,"first_error":STATE["first_error"],
    "cleanup_errors":CLEANUP,"io":IO,"late_close_controls_exit":True,
    "science_calls":0,"compiler_calls":0,"Owner_calls":0,"elapsed_seconds":time.monotonic()-START}
summary_raw = encode(summary)
need(len(summary_raw) <= 65536, "stdout_summary_cap")
need(sys.stdout.buffer.write(summary_raw) == len(summary_raw), "stdout_full_write")
sys.stdout.buffer.flush()
raise SystemExit(0 if ok else 1)
