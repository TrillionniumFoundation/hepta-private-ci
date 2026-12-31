"""Bounded original-byte I/O shared by the two separate fresh math processes."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import time
import zlib

TASK = "ndu-q4-joint-policy-parameter-29c21622-v1"
MATH_MF = "27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98"
PART = 3 << 20
LOGICAL_CAP, LOGICAL_TOTAL, CHUNK = 32 << 20, 512 << 20, 2 << 20
MATH_CAP, META_CAP = 48 << 20, 512 << 10
WORK, CLOSE, ABSOLUTE = 180, 60, 240
CPU_LIMITS = (150, 180)


def need(value, message):
    if value is not True:
        raise ValueError(message)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None), Fraction) and a == b


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "Duplicate JSON object key")
            out[k] = v
        return out
    def reject(_):
        raise ValueError("Float/nonfinite JSON is not an exact role original")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=reject, parse_constant=reject)


def encode(value):
    def wire(x):
        if type(x) is Fraction:
            need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 8192,
                 "Bounded result Fraction")
            return {"q": [str(x.numerator), str(x.denominator)]}
        if type(x) is dict:
            need(all(type(k) is str for k in x), "JSON string keys")
            return {k: wire(v) for k, v in x.items()}
        if type(x) in (tuple, list):
            return [wire(y) for y in x]
        need(x is None or type(x) in (str, bool, int), "No default serialization")
        return x
    return (json.dumps(wire(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def canonical(path):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), "Canonical absolute path")
    return path


def disjoint(a, b):
    need(a != b and a not in b.parents and b not in a.parents, "Separate complete namespaces")


def read(path, cap):
    path = canonical(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             "Bounded owned regular single-link original")
        chunks, remaining = [], cap + 1
        while remaining:
            b = os.read(fd, min(65536, remaining))
            if not b:
                break
            chunks.append(b); remaining -= len(b)
        raw = b"".join(chunks)
        after, current = os.fstat(fd), path.lstat()
        need(len(raw) == before.st_size and len(raw) <= cap
             and token(before) == token(after) == token(current)
             and before.st_mode == after.st_mode == current.st_mode
             and before.st_uid == after.st_uid == current.st_uid, "Full original EOF/token")
        return raw, token(before)
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inventory(root, file_cap=PART, total_cap=MATH_CAP + META_CAP, name_cap=512):
    root = canonical(root)
    found = {}
    total = 0
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "No links in original namespace")
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        need(p.is_file() and len(name.encode()) <= 256 and len(found) < name_cap,
             "Finite complete role namespace")
        body, state = read(p, file_cap)
        total += len(body)
        need(total <= total_cap, "Complete original aggregate cap")
        found[name] = {"pin": pin(body), "token": state}
    return found


def source_snapshot(root, manifest_sha):
    root = canonical(root)
    raw, state = read(root / "SOURCE_MANIFEST.json", 65536)
    need(pin(raw)["sha256"] == manifest_sha, "Exact source generation")
    mf = parse(raw)
    need(type(mf["files"]) is dict and 0 < len(mf["files"]) <= 63, "Complete finite source manifest")
    rows = inventory(root, 1 << 20, 2 << 20, 64)
    need(set(rows) == set(mf["files"]) | {"SOURCE_MANIFEST.json"}, "Complete source namespace")
    need(same(rows["SOURCE_MANIFEST.json"], {"pin": pin(raw), "token": state}), "Source manifest stable")
    for name, expected in mf["files"].items():
        need(same(rows[name]["pin"], expected), "Every source original byte")
    return rows


class Clock:
    def __init__(self, started_ns=None):
        now = time.monotonic_ns()
        need(started_ns is None or (type(started_ns) is int and 0 < started_ns <= now), "Inherited real bootstrap clock")
        self.started = now if started_ns is None else started_ns
        self.state = (False, self.started + ABSOLUTE * 10**9)
        self.signals = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ}
        self.alarm = None
        self.phase = "initialization"
        for sig in self.signals:
            signal.signal(sig, self.work)
        self.arm(self.started + WORK * 10**9)
        for key, limits in ((resource.RLIMIT_CPU, CPU_LIMITS),
                            (resource.RLIMIT_AS, (768 << 20,) * 2),
                            (resource.RLIMIT_FSIZE, (4 << 20,) * 2),
                            (resource.RLIMIT_NOFILE, (64, 64)),
                            (resource.RLIMIT_CORE, (0, 0))):
            resource.setrlimit(key, limits)
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "Available single CPU")
        os.sched_setaffinity(0, {min(cpus)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def arm(self, end):
        left = end - time.monotonic_ns()
        if left <= 0:
            self.hard(None, None)
        signal.setitimer(signal.ITIMER_REAL, left / 10**9)

    def close(self):
        old = signal.pthread_sigmask(signal.SIG_BLOCK, self.signals)
        try:
            self.state = (True, min(self.state[1], self.started + ABSOLUTE * 10**9,
                                    time.monotonic_ns() + CLOSE * 10**9))
            for sig in self.signals:
                signal.signal(sig, self.hard)
            self.arm(self.state[1])
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def hard(self, _sig, _frame):
        os._exit(124)

    def work(self, sig, _frame):
        phase = self.phase
        self.close()
        if self.alarm is None:
            self.alarm = {"signal": int(sig), "phase": phase,
                          "handler_observed_ns": time.monotonic_ns()}
        raise TimeoutError("Joint policy-parameter role mathematical work bound")

    def guard(self):
        need(self.state[0] is False, "No new mathematics after work closes")
        if time.monotonic_ns() >= self.started + WORK * 10**9:
            self.work(signal.SIGALRM, None)


class Writer:
    def __init__(self, root):
        self.root = root
        self.state = ({"math": 0, "meta": 0}, frozenset())
        self.completed = {}
        self.logical = {}
        self.logical_reserved = (0, frozenset())

    def put(self, name, raw, group="meta"):
        need(type(name) is str and len(name.encode()) <= 256
             and all(x not in ("", ".", "..") for x in name.split("/"))
             and len(name.split("/")) <= 2 and "\\" not in name and "\0" not in name,
             "Bounded relative role output")
        need(type(raw) is bytes and group in ("math", "meta"), "Original bytes and write category")
        counters, names = self.state
        limit = MATH_CAP if group == "math" else META_CAP
        need(name not in names and len(names) < 512 and counters[group] + len(raw) <= limit
             and len(raw) <= (PART if group == "math" else 256 << 10),
             "Nonrefundable role byte/file reservation")
        self.state = ({**counters, group: counters[group] + len(raw)}, names | {name})
        target = self.root / name
        if target.parent != self.root and not target.parent.exists():
            target.parent.mkdir(mode=0o700); sync(self.root)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view); need(n > 0, "Full original write"); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        sync(target.parent)
        need(read(target, PART if group == "math" else 256 << 10)[0] == raw, "Whole role readback")
        self.completed[name] = pin(raw)
        return self.completed[name]

    def json(self, name, value):
        return self.put(name, encode(value))

    def emit(self, name, raw):
        need(type(name) is str and re.fullmatch(r"[A-Z][A-Za-z0-9_.]{0,95}\.json",name) is not None
             and type(raw) is bytes and 0<len(raw)<=LOGICAL_CAP,"Complete mathematical logical name and bytes")
        count,names=self.logical_reserved
        need(name not in names and len(names)<119 and count+len(raw)<=LOGICAL_TOTAL,
             "Nonrefundable complete raw logical reservation before encoded writes")
        self.logical_reserved=(count+len(raw),names|{name})
        parts=[]
        for ordinal,offset in enumerate(range(0,len(raw),CHUNK)):
            body=raw[offset:offset+CHUNK]
            encoded=zlib.compress(body,1)
            need(len(encoded)<=PART,"Bounded complete compressed logical chunk")
            filename="math/"+name+".part%02d"%ordinal
            stored=self.put(filename,encoded,"math")
            parts.append({"file":filename,"offset":offset,"raw_pin":pin(body),"pin":stored})
        self.logical[name]={"pin":pin(raw),"parts":parts}
        return pin(raw)

    def logical_index(self, complete=True):
        need((len(self.logical)==119 if complete else 0<len(self.logical)<=119) and
             self.logical_reserved[0]==sum(x["pin"]["bytes"] for x in self.logical.values()),
             "Complete bounded logical outputs")
        return {"schema":"ndu.q4.joint-policy-parameter-logical-parts.v1","files":self.logical,
                "codec":"zlib-level1-per-raw-chunk","raw_chunk_bytes":CHUNK,"part_file_cap":PART,
                "logical_cap":LOGICAL_CAP,"total_cap":LOGICAL_TOTAL,"encoded_total_cap":MATH_CAP,
                "reserved_logical_bytes":self.logical_reserved[0],"reservation_refunds":0,
                "complete":len(self.logical)==119}


def load_logical(root,index,name,complete=True):
    need(type(index) is dict and set(index)=={"schema","files","codec","raw_chunk_bytes","part_file_cap",
         "logical_cap","total_cap","encoded_total_cap","reserved_logical_bytes","reservation_refunds","complete"}
         and index["schema"]=="ndu.q4.joint-policy-parameter-logical-parts.v1"
         and index["codec"]=="zlib-level1-per-raw-chunk" and same(index["raw_chunk_bytes"],CHUNK)
         and same(index["part_file_cap"],PART) and same(index["logical_cap"],LOGICAL_CAP)
         and same(index["total_cap"],LOGICAL_TOTAL) and same(index["encoded_total_cap"],MATH_CAP)
         and same(index["reservation_refunds"],0) and type(index["files"]) is dict
         and (len(index["files"])==119 if complete else 0<len(index["files"])<=119)
         and same(index["complete"],len(index["files"])==119),"Exact compressed logical index")
    total=index["reserved_logical_bytes"]
    need(type(total) is int and 0<total<=LOGICAL_TOTAL and
         total==sum(x["pin"]["bytes"] for x in index["files"].values()),"Complete logical total")
    row=index["files"][name]
    need(type(row) is dict and set(row)=={"pin","parts"} and type(row["parts"]) is list,"Whole logical record")
    size=row["pin"]["bytes"]
    need(type(size) is int and 0<size<=LOGICAL_CAP and len(row["parts"])==(size+CHUNK-1)//CHUNK,
         "Finite complete raw chunk count")
    chunks=[]
    for j,part in enumerate(row["parts"]):
        filename="math/"+name+".part%02d"%j
        need(type(part) is dict and set(part)=={"file","offset","raw_pin","pin"}
             and part["file"]==filename and same(part["offset"],j*CHUNK),"Continuous raw chunk order")
        encoded,_=read(root/filename,PART)
        need(same(pin(encoded),part["pin"]),"Full encoded byte/SHA/EOF")
        expected=min(CHUNK,size-j*CHUNK)
        decoder=zlib.decompressobj()
        body=decoder.decompress(encoded,expected+1)
        need(len(body)==expected and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
             and same(pin(body),part["raw_pin"]),"Bounded exact raw chunk without trailing streams")
        chunks.append(body)
    raw=b"".join(chunks)
    need(len(raw)==size and same(pin(raw),row["pin"]),"Whole original logical bytes, not an encoded digest")
    return raw
