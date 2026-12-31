"""Registered CPU600 carrier; original utility roles and no cloud API."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
import zipfile

TASK = "ndu-objective-clock-colab-29c21622-tomas-v1"
PARENT_TASK = "objective-clock-semantics-reference-29c21622-v1"
PARENT_MF = "57fb325547853e7ff9ea599191bbdf6c3c6fcc56cbb54a943928efbb3481ffa1"
PARENT_ZIP = {"bytes": 123891, "sha256": "686636fadef5f523d2d6290ecf0ad754d0df2fc07d8221cbeda6520502e52c5b"}
PROFILE = "private-ml-cpu600-as16g-art96m-v1"
PROCESS_PROFILE = {"name": "private-cpu-process-600-as16g-v1", "wall_seconds": 600,
    "cpu_soft_seconds": 550, "cpu_hard_seconds": 560, "address_space_bytes": 16 << 30,
    "file_bytes": 4 << 20, "nofile": 64, "core_bytes": 0, "nice": 15,
    "affinity_count": 1, "scope": "scientific-child-process", "cgroup_enforced": False,
    "aggregate_memory_or_CPU_quota_claimed": False}
PART_SIZE, PART_COUNT = 3 << 20, 12
LOGICAL_CAP = PART_SIZE * PART_COUNT
META_CAP, LOG_CAP = 128 << 10, 2 << 20
WRITE_CAP, NAME_CAP = 52 << 20, 128
WORK_SECONDS, CLOSE_SECONDS, ABSOLUTE_SECONDS = 90, 30, 120
FLAGS = ("exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
         "full_preservation_and_resources_reviewed", "private_cpu600_account_request_reviewed")
OWNED = None


def need(value, message):
    if value is not True:
        raise ValueError(message)


def exact(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "Duplicate JSON key")
            out[key] = value
        return out
    def reject(_):
        raise ValueError("Floating/nonfinite JSON outside this contract")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=reject, parse_constant=reject)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, cap):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), "Canonical original path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             "Bounded owned regular single-link original")
        chunks, remaining = [], cap + 1
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            chunks.append(block); remaining -= len(block)
        raw = b"".join(chunks)
        after, current = os.fstat(fd), path.lstat()
        need(len(raw) == before.st_size and len(raw) <= cap
             and token(before) == token(after) == token(current)
             and before.st_mode == after.st_mode == current.st_mode
             and before.st_uid == after.st_uid == current.st_uid, "Whole stable bytes and EOF")
        return raw, token(before)
    finally:
        os.close(fd)


def kill_owned():
    if OWNED is not None:
        try:
            os.killpg(OWNED.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


class Clock:
    def __init__(self):
        self.started = time.monotonic_ns()
        self.state = (False, self.started + ABSOLUTE_SECONDS * 10**9)
        self.alarm = None
        self.signals = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ}
        for sig in self.signals:
            signal.signal(sig, self.work)
        self.arm(self.started + WORK_SECONDS * 10**9)
        for kind, limits in ((resource.RLIMIT_CPU, (90, 120)),
                             (resource.RLIMIT_AS, (512 << 20,) * 2),
                             (resource.RLIMIT_FSIZE, (4 << 20,) * 2),
                             (resource.RLIMIT_NOFILE, (64, 64)),
                             (resource.RLIMIT_CORE, (0, 0))):
            resource.setrlimit(kind, limits)
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "One available CPU")
        os.sched_setaffinity(0, {min(cpus)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def arm(self, end):
        remaining = end - time.monotonic_ns()
        if remaining <= 0:
            self.hard(None, None)
        signal.setitimer(signal.ITIMER_REAL, remaining / 10**9)

    def close(self):
        # Single-threaded POSIX carrier: block the registered signals during
        # complete state publication and handler/timer installation.
        old = signal.pthread_sigmask(signal.SIG_BLOCK, self.signals)
        try:
            self.state = (True, min(self.state[1], self.started + ABSOLUTE_SECONDS * 10**9,
                                    time.monotonic_ns() + CLOSE_SECONDS * 10**9))
            for sig in self.signals:
                signal.signal(sig, self.hard)
            self.arm(self.state[1])
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def hard(self, _sig, _frame):
        try:
            kill_owned()
        finally:
            os._exit(124)

    def work(self, sig, _frame):
        self.close()
        self.alarm = {"signal": int(sig), "observed_ns": time.monotonic_ns()}
        kill_owned()
        raise TimeoutError("Carrier work bound reached")


class Writer:
    def __init__(self, root):
        self.root = root
        self.state = (0, frozenset(), {})
        self.dirs = {root}
        self.fds = {}

    def path(self, name):
        need(type(name) is str and name and len(name.encode("utf-8")) <= 512
             and len(name.split("/")) <= 8 and all(p not in ("", ".", "..") for p in name.split("/"))
             and "\\" not in name and "\0" not in name, "Bounded relative output name")
        return self.root / name

    def directory(self, path):
        if path in self.dirs:
            return
        self.directory(path.parent)
        path.mkdir(mode=0o700)
        sync(path.parent)
        self.dirs.add(path)

    def append(self, name, raw, cap):
        need(type(raw) is bytes, "Original byte write")
        total, names, lengths = self.state
        new_length = lengths.get(name, 0) + len(raw)
        need(total + len(raw) <= WRITE_CAP and len(names | {name}) <= NAME_CAP
             and new_length <= cap, "Nonrefundable carrier write bound")
        path = self.path(name)
        self.state = (total + len(raw), names | {name}, {**lengths, name: new_length})
        if name not in self.fds:
            self.directory(path.parent)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            self.fds[name] = fd
            os.fchmod(fd, 0o600)
            sync(path.parent)
        view = memoryview(raw)
        while view:
            done = os.write(self.fds[name], view)
            need(done > 0, "Complete write")
            view = view[done:]
        os.fsync(self.fds[name])
        sync(path.parent)

    def put(self, name, raw, cap=META_CAP):
        need(name not in self.state[1], "Create-only output")
        self.append(name, raw, cap)
        os.close(self.fds.pop(name))

    def json(self, name, value):
        self.put(name, encode(value))

    def finish(self):
        for fd in self.fds.values():
            os.fsync(fd); os.close(fd)
        self.fds.clear()


def package(raw, expected_manifest, maximum_members=64):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [x.filename for x in infos]
        need(0 < len(names) <= maximum_members and len(names) == len(set(names))
             and not archive.comment and sum(x.file_size for x in infos) <= 1 << 20,
             "Complete bounded source ZIP")
        bodies = {}
        for item in infos:
            name = item.filename
            need(name and len(name.encode("utf-8")) <= 512 and not name.startswith("/")
                 and "\\" not in name and all(x not in ("", ".", "..") for x in name.split("/"))
                 and item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 1
                 and not item.is_dir() and stat.S_ISREG(item.external_attr >> 16)
                 and not item.extra and item.file_size <= 256 << 10, "Stored source member")
            body = archive.read(item)
            need(len(body) == item.file_size, "Whole source member and CRC")
            bodies[name] = body
    manifest = bodies["SOURCE_MANIFEST.json"]
    need(pin(manifest)["sha256"] == expected_manifest, "Exact source manifest")
    mf = parse(manifest)
    need(type(mf["files"]) is dict and set(bodies) == set(mf["files"]) | {"SOURCE_MANIFEST.json"},
         "Whole source closure")
    for name, row in mf["files"].items():
        need(exact(pin(bodies[name]), row), "Every source byte and typed pin")
    return bodies


def utility_snapshot(source):
    names = {p.name for p in source.iterdir()}
    raw, t = read(source / "SOURCE_MANIFEST.json", 65536)
    need(pin(raw)["sha256"] == PARENT_MF, "Frozen utility source")
    mf = parse(raw)
    need(names == set(mf["files"]) | {"SOURCE_MANIFEST.json"}, "Exact utility namespace")
    rows = {"SOURCE_MANIFEST.json": {"pin": pin(raw), "token": t}}
    for name, p in sorted(mf["files"].items()):
        body, state = read(source / name, 128 << 10)
        need(exact(pin(body), p), "Every utility source byte")
        rows[name] = {"pin": pin(body), "token": state}
    return rows


def child(writer, clock, role, argv, cwd):
    global OWNED
    started = time.monotonic_ns()
    deadline = started + 20 * 10**9
    normal = {"role": role, "argv": argv, "cwd": str(cwd), "shell": False,
              "new_session": True, "timeout_seconds": 20, "term_to_kill_seconds": 2,
              "source_manifest_sha256": PARENT_MF}
    writer.json("raw/meta/" + role + ".NORMAL.json", normal)
    streams = {s: {"seen": 0, "stored": 0, "eof": False} for s in ("stdout", "stderr")}
    for s in streams:
        writer.append("raw/logs/" + role + "." + s, b"", LOG_CAP)
    result = {"schema": "objective-clock-colab-child-lifecycle-v1", "normal": normal,
              "started_ns": started, "ended_ns": None, "pid": None, "returncode": None,
              "term_sent": False, "kill_sent": False, "streams": streams,
              "error": None, "complete": False, "h_scheduler_observation_claimed": False}
    sel = selectors.DefaultSelector()
    proc = None
    try:
        proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                close_fds=True, start_new_session=True,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                                     "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        OWNED = proc
        result["pid"] = proc.pid
        for name, stream in (("stdout", proc.stdout), ("stderr", proc.stderr)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, name)
        while sel.get_map() or proc.poll() is None:
            now = time.monotonic_ns()
            if now >= deadline and not result["term_sent"]:
                result["term_sent"] = True
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            if now >= deadline + 2 * 10**9:
                result["kill_sent"] = True
                kill_owned()
                if proc.poll() is None:
                    proc.wait(timeout=1)
            for key, _ in sel.select(0.05):
                name = key.data
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    streams[name]["eof"] = True
                    sel.unregister(key.fileobj); key.fileobj.close()
                else:
                    streams[name]["seen"] += len(block)
                    writer.append("raw/logs/" + role + "." + name, block, LOG_CAP)
                    streams[name]["stored"] += len(block)
        result["returncode"] = proc.wait(timeout=1)
        result["complete"] = all(x["eof"] and x["seen"] == x["stored"] for x in streams.values())
    except BaseException as exc:
        clock.close()
        result["error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        kill_owned()
        if proc is not None:
            try:
                result["returncode"] = proc.wait(timeout=1)
            except Exception as wait_error:
                result["wait_error"] = type(wait_error).__name__
        raise
    finally:
        sel.close()
        if proc is not None:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
            if proc.poll() is not None:
                OWNED = None
        result["ended_ns"] = time.monotonic_ns()
        for name in streams:
            raw, _ = read(writer.path("raw/logs/" + role + "." + name), LOG_CAP)
            streams[name]["pin"] = pin(raw)
        writer.json("raw/meta/" + role + ".LIFECYCLE.json", result)
    return result


PRODUCER_NAMES = {
    "SOURCE_BEFORE.json", "ROOT_REVIEW.original.json", "SOURCE_MANIFEST.original.json",
    "FIXED_INPUTS.original.json", "MUTATIONS.original.json", "CASES.jsonl", "NEGATIVES.jsonl",
    "SOURCE_AFTER.json", "RESULT.json", "INDEX.json", "RECEIPT.json"}
READER_NAMES = {
    "SOURCE_BEFORE.json", "ROOT_REVIEW.original.json", "SOURCE_MANIFEST.original.json",
    "PRODUCER_FILES.json", "SOURCE_AFTER.json", "RESULT.json", "INDEX.json", "RECEIPT.json"}


def role_gate(role, directory, source, life, review_raw, writer):
    need(life["complete"] is True and type(life["returncode"]) is int and life["returncode"] == 0
         and life["term_sent"] is False and life["kill_sent"] is False and life["error"] is None,
         "Actual successful full-stream child required")
    expected = PRODUCER_NAMES if role == "producer" else READER_NAMES
    need({p.name for p in directory.iterdir()} == expected, "Exact successful role namespace")
    raws, inventory = {}, {}
    for name in sorted(expected):
        body, t = read(directory / name, LOG_CAP if name.endswith(".jsonl") else META_CAP)
        raws[name] = body; inventory[name] = {"pin": pin(body), "token": t}
    need(sum(len(x) for x in raws.values()) <= 8 << 20, "Original role aggregate")
    index, receipt, result = (parse(raws[n]) for n in ("INDEX.json", "RECEIPT.json", "RESULT.json"))
    need(type(index) is dict and set(index) == {"files", "reserved_bytes"}
         and type(index["files"]) is dict and type(index["reserved_bytes"]) is int
         and 0 <= index["reserved_bytes"] <= 8 << 20
         and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == expected,
         "Complete typed role index")
    for name, p in index["files"].items():
        need(exact(pin(raws[name]), p), "Every indexed original byte")
    need(sum(p["bytes"] for p in index["files"].values()) == index["reserved_bytes"],
         "Exact successful reservation sum")
    need(exact(receipt, {"passed": True, "mode": role, "task": PARENT_TASK,
                        "source_manifest_sha256": PARENT_MF, "index": pin(raws["INDEX.json"])}),
         "Original role receipt")
    snapshot = utility_snapshot(source)
    need(exact(parse(raws["SOURCE_BEFORE.json"]), snapshot)
         and exact(parse(raws["SOURCE_AFTER.json"]), snapshot), "Same source inodes and bytes")
    need(raws["ROOT_REVIEW.original.json"] == review_raw
         and raws["SOURCE_MANIFEST.original.json"] == read(source / "SOURCE_MANIFEST.json", 65536)[0],
         "Exact review and manifest originals")
    need(result["passed"] is True and exact(result["positive_cases"], 14)
         and exact(result["negative_cases"], 16) and exact(result["independent_case_checks"], 30)
         and result["root_actual_admission"] is None, "Registered role result")
    stdout = read(writer.path("raw/logs/" + role + ".stdout"), LOG_CAP)[0]
    need(exact(parse(stdout), {"passed": True, "mode": role,
                              "result": pin(raws["RESULT.json"]), "index": pin(raws["INDEX.json"])}),
         "Full stdout identifies original close")
    if role == "producer":
        need(result["schema"] == "objective-clock-reference-result-v1"
             and exact(result["construction_counts"], {"root_constructions": 3, "row_calls": 23,
                      "graph_evaluations": 13, "node_rows": 54, "nominal_paths": 27}),
             "Producer registered counts")
        for name in ("FIXED_INPUTS", "MUTATIONS"):
            need(raws[name + ".original.json"] == read(source / (name + ".json"), 65536)[0],
                 "Complete registered inputs")
        for name, count in (("CASES.jsonl", 14), ("NEGATIVES.jsonl", 16)):
            rows = raws[name].splitlines(keepends=True)
            need(len(rows) == count and all(x.endswith(b"\n") and len(x) <= META_CAP for x in rows),
                 "Complete registered record streams")
            for row in rows:
                parse(row)
    else:
        need(result["schema"] == "objective-clock-saved-result-v1"
             and exact(result["root_constructions"], 0) and exact(result["producer_imports"], 0)
             and result["source_manifest_sha256"] == PARENT_MF, "Fresh saved-only result")
    return {"role": role, "path": str(directory), "inventory": inventory,
            "result": pin(raws["RESULT.json"]), "index": pin(raws["INDEX.json"]),
            "receipt": pin(raws["RECEIPT.json"]), "source_tokens_equal": True}


class SplitSink:
    def __init__(self, writer):
        self.writer, self.position = writer, 0
        self.hasher = hashlib.sha256()
        self.names = ["UTILITY.part%02d" % i for i in range(PART_COUNT)]
        for name in self.names:
            writer.append(name, b"", PART_SIZE)

    def tell(self):
        return self.position

    def seek(self, *_):
        raise OSError("Append-only logical ZIP")

    def write(self, value):
        raw = bytes(value)
        need(self.position + len(raw) <= LOGICAL_CAP, "Logical ZIP high-water bound")
        count, offset = len(raw), 0
        while offset < count:
            ordinal, local = divmod(self.position, PART_SIZE)
            length = min(count - offset, PART_SIZE - local)
            block = raw[offset:offset + length]
            self.writer.append(self.names[ordinal], block, PART_SIZE)
            self.hasher.update(block)
            self.position += length; offset += length
        return count

    def flush(self):
        for name in self.names:
            os.fsync(self.writer.fds[name])
        sync(self.writer.root)


def raw_inventory(raw_root):
    rows, categories = {}, {"producer": 0, "reader": 0, "logs": 0, "meta": 0, "source": 0}
    count = {k: 0 for k in categories}
    for directory, subdirs, files in os.walk(raw_root, followlinks=False):
        base = Path(directory)
        need(not base.is_symlink() and stat.S_ISDIR(base.lstat().st_mode), "Raw directory")
        for name in subdirs:
            p = base / name
            need(not p.is_symlink() and stat.S_ISDIR(p.lstat().st_mode), "No raw directory links")
        for name in files:
            path = base / name
            relative = path.relative_to(raw_root).as_posix()
            need(len(relative.encode()) <= 512 and len(relative.split("/")) <= 8,
                 "Archive UTF8 name/depth")
            first = relative.split("/")[0]
            group = first if first in ("producer", "reader", "logs", "meta") else "source"
            cap = LOG_CAP if (first == "logs" or name.endswith(".jsonl")) else META_CAP
            if relative == "inputs/CARRIER_SOURCE.zip":
                cap = 512 << 10
            raw, state = read(path, cap)
            categories[group] += len(raw); count[group] += 1
            rows[relative] = {"pin": pin(raw), "token": state}
    limits = {"producer": (16, 8 << 20), "reader": (16, 8 << 20),
              "logs": (4, 8 << 20), "meta": (32, 4 << 20), "source": (28, 1 << 20)}
    need(len(rows) <= 96 and all(count[k] <= limits[k][0] and categories[k] <= limits[k][1]
                                for k in limits), "Whole success or failure raw inventory bound")
    return rows, categories


def archive_all(writer):
    raw_root = writer.root / "raw"
    rows, categories = raw_inventory(raw_root)
    sink = SplitSink(writer)
    with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name in sorted(rows):
            body, state = read(raw_root / name, max(LOG_CAP, rows[name]["pin"]["bytes"]))
            need(exact({"pin": pin(body), "token": state}, rows[name]), "Stable archive source")
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, body)
    sink.flush()
    after, after_categories = raw_inventory(raw_root)
    need(exact(after, rows) and exact(categories, after_categories), "Complete unchanged raw tree")
    parts, body_parts = [], []
    for ordinal, name in enumerate(sink.names):
        body, state = read(writer.root / name, PART_SIZE)
        length = min(PART_SIZE, max(0, sink.position - ordinal * PART_SIZE))
        need(len(body) == length, "Every physical part including empty tails")
        parts.append({"ordinal": ordinal, "name": name, "offset": ordinal * PART_SIZE,
                      "pin": pin(body), "token": state})
        body_parts.append(body)
    # This is bounded memory, never a third whole ZIP work file.
    whole = b"".join(body_parts)
    need(len(whole) == sink.position and hashlib.sha256(whole).hexdigest() == sink.hasher.hexdigest(),
         "Whole logical stream")
    with zipfile.ZipFile(io.BytesIO(whole)) as archive:
        need(archive.namelist() == sorted(rows) and not archive.comment, "Whole logical ZIP namespace")
        for item in archive.infolist():
            need(item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 1
                 and not item.is_dir(), "Single-disk stored ZIP")
            need(exact(pin(archive.read(item)), rows[item.filename]["pin"]), "Every member SHA/EOF/CRC")
    return {"schema": "objective-clock-colab-parts-v1", "complete": True,
            "logical": pin(whole), "split_bytes": PART_SIZE, "logical_cap": LOGICAL_CAP,
            "parts": parts, "members": rows, "raw_category_bytes": categories,
            "single_disk_zip": True, "third_full_archive_file_created": False}


def checked_plan(raw, carrier_raw, own_raw):
    plan = parse(raw)
    need(type(plan) is dict and set(plan) == {"schema", "task", "approved", "flags", "provider",
         "account", "profile", "carrier_manifest_sha256", "carrier_source_archive",
         "entry", "utility_source_manifest_sha256", "utility_source_archive", "future_actual"},
         "Exact root plan schema")
    need(plan["schema"] == "objective-clock-colab-root-plan-v1" and plan["task"] == TASK
         and plan["approved"] is True and type(plan["flags"]) is dict
         and set(plan["flags"]) == set(FLAGS) and all(plan["flags"][k] is True for k in FLAGS),
         "Root preauthorization of this exact mechanical rule")
    need(plan["provider"] == "colab" and plan["account"] == "tomas" and plan["profile"] == PROFILE
         and plan["utility_source_manifest_sha256"] == PARENT_MF
         and exact(plan["utility_source_archive"], PARENT_ZIP) and plan["future_actual"] is None
         and exact(pin(carrier_raw), plan["carrier_source_archive"])
         and exact(pin(own_raw), plan["entry"]), "Frozen source/input/account/profile")
    return plan


def execute_roles(writer, clock):
    work = writer.root
    input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    need(input_root.is_absolute() and input_root == input_root.resolve()
         and input_root.parent == work.parent
         and {p.name for p in input_root.iterdir()} == {"CARRIER_SOURCE.zip", "ROOT_PLAN.json"},
         "Exact official private input placement")
    carrier_raw, _ = read(input_root / "CARRIER_SOURCE.zip", 512 << 10)
    plan_raw, _ = read(input_root / "ROOT_PLAN.json", 65536)
    own_raw, own_token = read(Path(__file__).absolute(), 128 << 10)
    for name, body in (("inputs/CARRIER_SOURCE.zip", carrier_raw), ("inputs/ROOT_PLAN.json", plan_raw),
                       ("runtime/COLAB_ENTRY.actual.py", own_raw)):
        writer.put("raw/" + name, body, 512 << 10 if name.endswith(".zip") else META_CAP)
    plan = checked_plan(plan_raw, carrier_raw, own_raw)
    source = package(carrier_raw, plan["carrier_manifest_sha256"])
    need(source["COLAB_ENTRY.py"] == own_raw, "Actual cloud entry equals frozen package")
    utility_zip = source["provenance/UTILITY_SOURCE.zip"]
    need(exact(pin(utility_zip), PARENT_ZIP), "Original utility ZIP")
    utility = package(utility_zip, PARENT_MF, maximum_members=17)
    need(len(utility) == 17 and sum(map(len, utility.values())) == 121931,
         "Original complete seventeen-member utility source")
    for name in utility:
        need("/" not in name, "Flat original utility source")
    attest_path = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    need(attest_path == work / "hepta-input-attestation.json", "Official input attestation path")
    att_raw, _ = read(attest_path, 65536)
    resource_raw, _ = read(work / "hepta-process-resources.json", 65536)
    writer.put("raw/runtime/INPUT_ATTESTATION.before.original.json", att_raw)
    writer.put("raw/runtime/PROCESS_RESOURCES.original.json", resource_raw)
    att, res = parse(att_raw), parse(resource_raw)
    expected_files = [{"name": n, **pin(b)} for n, b in
                      (("CARRIER_SOURCE.zip", carrier_raw), ("ROOT_PLAN.json", plan_raw))]
    need(att["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
         and att["router_binding"]["task_id"] == TASK
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is None
         and exact(sorted(att["files"], key=lambda x: x["name"]), expected_files)
         and att["total_bytes"] == len(carrier_raw) + len(plan_raw)
         and att["input_root"] == str(input_root), "Actual private input binding")
    need(res["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
         and exact(res["profile"], PROCESS_PROFILE) and res["cgroup_enforced"] is False
         and res["code_sha256"] == pin(own_raw)["sha256"]
         and all(exact(att[k], res["identity"][k]) for k in
                 ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")),
         "Actual resource/owner identity")
    limits = {"CPU": (550, 560), "AS": (16 << 30, 16 << 30),
              "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}
    need(set(res["actual_rlimits"]) == set(limits), "Complete actual process limits")
    for name, bounds in limits.items():
        values = res["actual_rlimits"][name]
        need(type(values) is list and len(values) == 2
             and all(type(v) is int and 0 <= v <= upper for v, upper in zip(values, bounds)),
             "Typed original process limits")
    need(type(res["nice"]) is int and res["nice"] >= 15
         and type(res["affinity"]) is list and len(res["affinity"]) == 1
         and type(res["affinity"][0]) is int and res["affinity"][0] >= 0,
         "Original single CPU and niceness")
    for name, body in sorted(utility.items()):
        writer.put("raw/utility_source/" + name, body)
    utility_root = work / "raw/utility_source"
    before = utility_snapshot(utility_root)
    writer.json("raw/meta/UTILITY_SOURCE_BEFORE.json", before)
    root_review = {"schema": "objective-clock-root-review-v1", "approved": True,
                   "mode": "producer", "task": PARENT_TASK,
                   "source_manifest_sha256": PARENT_MF, "producer": None}
    producer_review = encode(root_review)
    writer.put("raw/meta/ROOT_PRODUCER_REVIEW.derived.json", producer_review)
    producer = work / "raw/producer"
    argv = [sys.executable, "-E", "-s", "-S", "-B", "-u", str(utility_root / "run_reference.py"),
            "--out", str(producer), "--source-sha", PARENT_MF,
            "--review", str(work / "raw/meta/ROOT_PRODUCER_REVIEW.derived.json"),
            "--review-sha", pin(producer_review)["sha256"]]
    life_p = child(writer, clock, "producer", argv, work)
    gate_p = role_gate("producer", producer, utility_root, life_p, producer_review, writer)
    writer.json("raw/meta/PRODUCER_MECHANICAL_GATE.json", gate_p)
    root_review["mode"] = "reader"
    root_review["producer"] = {"path": str(producer), "index_sha256": gate_p["index"]["sha256"],
                              "receipt_sha256": gate_p["receipt"]["sha256"]}
    reader_review = encode(root_review)
    writer.put("raw/meta/ROOT_READER_REVIEW.derived.json", reader_review)
    writer.json("raw/meta/MECHANICAL_READER_BINDING.json",
                {"schema": "objective-clock-mechanical-binding-v1", "root_plan": pin(plan_raw),
                 "producer_gate": pin(read(work / "raw/meta/PRODUCER_MECHANICAL_GATE.json", META_CAP)[0]),
                 "reader_review": pin(reader_review), "root_future_actual_observation_claimed": False,
                 "approval_meaning": "Exact rule preauthorized; actual originals mechanically bound."})
    reader = work / "raw/reader"
    argv = [sys.executable, "-E", "-s", "-S", "-B", "-u", str(utility_root / "read_saved.py"),
            "--out", str(reader), "--source-sha", PARENT_MF,
            "--review", str(work / "raw/meta/ROOT_READER_REVIEW.derived.json"),
            "--review-sha", pin(reader_review)["sha256"], "--producer", str(producer)]
    life_r = child(writer, clock, "reader", argv, work)
    gate_r = role_gate("reader", reader, utility_root, life_r, reader_review, writer)
    writer.json("raw/meta/READER_MECHANICAL_GATE.json", gate_r)
    after = utility_snapshot(utility_root)
    need(exact(before, after), "One unchanged source namespace through both roles")
    writer.json("raw/meta/UTILITY_SOURCE_AFTER.json", after)
    own_after, t = read(Path(__file__).absolute(), META_CAP)
    need(own_after == own_raw and t == own_token, "Actual carrier source unchanged")
    need(read(input_root / "ROOT_PLAN.json", 65536)[0] == plan_raw
         and read(input_root / "CARRIER_SOURCE.zip", 512 << 10)[0] == carrier_raw,
         "Whole private inputs unchanged")
    return {"producer": gate_p, "reader": gate_r, "two_fresh_processes": True,
            "producer_and_reader_pids_distinct": life_p["pid"] != life_r["pid"],
            "manual_intermediate_root_observation_claimed": False}


def source_input_snapshot():
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    paths = {"entry": (Path(__file__).absolute(), META_CAP),
             "carrier_archive": (root / "CARRIER_SOURCE.zip", 512 << 10),
             "root_plan": (root / "ROOT_PLAN.json", 65536)}
    out = {}
    for key, (path, cap) in paths.items():
        body, t = read(path, cap)
        out[key] = {"path": str(path), "pin": pin(body), "token": t}
    return out


def main():
    clock, writer = None, None
    passed, roles, manifest, errors, before = False, None, None, [], None
    try:
        clock = Clock.__new__(Clock)
        Clock.__init__(clock)
        work = Path.cwd()
        need(work.is_absolute() and work == work.resolve() and str(work).startswith("/content/"),
             "Official Colab work path")
        writer = Writer(work)
        writer.directory(work / "raw")
        writer.json("raw/meta/CARRIER_RESOURCE_OBSERVATION.json",
                    {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                     "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                     "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                     "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                     "affinity": sorted(os.sched_getaffinity(0)),
                     "nice": os.getpriority(os.PRIO_PROCESS, 0), "pid": os.getpid(),
                     "started_ns": clock.started, "work_seconds": WORK_SECONDS,
                     "absolute_seconds": ABSOLUTE_SECONDS})
        before = source_input_snapshot()
        writer.json("raw/meta/CARRIER_INPUT_SOURCE_BEFORE.json", before)
        roles = execute_roles(writer, clock)
        need(roles["producer_and_reader_pids_distinct"] is True, "Two actual process identities")
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, "signals"):
            kill_owned()
            os._exit(124)
        clock.close()
        message = str(exc)
        errors.append({"stage": "work", "type": type(exc).__name__, "message": message[:4000],
                       "message_truncated": len(message) > 4000})
    finally:
        if clock is not None:
            clock.close()
        kill_owned()
        if writer is not None:
            try:
                after = source_input_snapshot()
                writer.json("raw/meta/CARRIER_INPUT_SOURCE_AFTER.json", after)
                need(before is not None and exact(before, after), "All source/input pins and tokens unchanged")
                utility_root = writer.root / "raw/utility_source"
                if utility_root.is_dir():
                    writer.json("raw/meta/UTILITY_SOURCE_FINAL_AFTER.json", utility_snapshot(utility_root))
            except BaseException as exc:
                passed = False
                errors.append({"stage": "source_after", "type": type(exc).__name__,
                               "message": str(exc)[:4000], "message_truncated": len(str(exc)) > 4000})
            try:
                writer.json("raw/meta/CARRIER_CLOSE.json",
                            {"schema": "objective-clock-colab-close-v1", "passed": passed,
                             "roles": roles, "errors": errors, "alarm": clock.alarm,
                             "started_ns": clock.started, "close_deadline_ns": clock.state[1],
                             "work_seconds": WORK_SECONDS, "absolute_seconds": ABSOLUTE_SECONDS,
                             "root_actual_admission": None, "cloud_release_claimed": False})
                manifest = archive_all(writer)
                writer.json("UTILITY.manifest.json", manifest)
            except BaseException as exc:
                passed = False
                errors.append({"stage": "archive", "type": type(exc).__name__,
                               "message": str(exc)[:4000], "message_truncated": len(str(exc)) > 4000})
            try:
                writer.json("UTILITY.STATE.json",
                            {"schema": "objective-clock-colab-state-v1", "task": TASK, "passed": passed,
                             "utility_source_manifest_sha256": PARENT_MF,
                             "archive": None if manifest is None else
                                        {"manifest": pin(encode(manifest)), "logical": manifest["logical"]},
                             "errors": errors, "root_actual_admission": None,
                             "mechanical_binding_only": True, "cloud_release_claimed": False,
                             "parent_reserved_bytes_before_state": writer.state[0],
                             "reservation_refunds": 0, "child_originals_extra_cap": 16 << 20})
                writer.finish()
            except BaseException as exc:
                passed = False
                print("Close preservation failure: " + type(exc).__name__, file=sys.stderr, flush=True)
        print(json.dumps({"schema": "objective-clock-colab-exit-v1", "passed": passed,
                          "task": TASK, "root_actual_admission": None}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())





