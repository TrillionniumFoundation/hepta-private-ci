"""Metadata and bounded durable IO; no scientific module is imported here."""
import ast, collections, fractions, gzip, hashlib, importlib, io, json, math
import encodings.ascii, encodings.cp437, encodings.latin_1, encodings.utf_8
import os, pathlib, re, resource, signal, stat, struct, sys, time, types, zipfile

KEY = "wsp-bd719729-train30-signed12-absolute-margin-v1"
MIB = 1 << 20
INPUTS = {
    "domain": {
        "bytes": 771029,
        "sha256": "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"
    },
    "truth": {
        "bytes": 189963,
        "sha256": "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"
    },
    "joint": {
        "bytes": 73856,
        "sha256": "d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"
    },
    "cheap": {
        "bytes": 11965,
        "sha256": "4c819cb15f4bc10b401b0a10b4b70f39ded5524ab527bac551b9ba8d494c94b1"
    }
}
FILE_CAP, TREE_CAP, FILE_COUNT = 4*MIB, 16*MIB, 128
WORK_SECONDS, CHILD_SECONDS = 100.0, 114.0
HANDLED = {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM}
ROOT = pathlib.Path(__file__).resolve().parent

def need(ok, code):
    if not ok:
        raise ValueError(code)

def json_load(raw):
    def pairs(v):
        d = {}
        for k, x in v:
            need(k not in d, "DUPLICATE_JSON_KEY")
            d[k] = x
        return d
    def invalid(v):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def regular(path, expected=None, cap=FILE_CAP, keep=True):
    p = pathlib.Path(path)
    need(p.is_absolute() and str(p.resolve(strict=True)) == str(p), "CANONICAL_REGULAR_PATH")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap,
             "REGULAR_SINGLE_LINK_FILE_BOUND")
        out, total, h = [], 0, hashlib.sha256()
        while True:
            part = os.read(fd, min(131072, cap+1-total))
            if not part:
                break
            h.update(part); total += len(part)
            need(total <= cap, "FILE_CAP")
            if keep:
                out.append(part)
        b, c = os.fstat(fd), p.lstat()
        stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns, x.st_mode, x.st_nlink)
        need(stamp(a) == stamp(b) == stamp(c) and total == a.st_size, "STABLE_COMPLETE_READ")
        desc = {"bytes": total, "sha256": h.hexdigest()}
        if expected is not None:
            need(desc == expected, "EXPECTED_FILE_BYTES")
        return b"".join(out) if keep else desc
    finally:
        os.close(fd)

def dirsync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def wire(value):
    remaining = [FILE_CAP]
    def convert(v):
        if type(v) is fractions.Fraction:
            bits = max(abs(v.numerator).bit_length(), v.denominator.bit_length())
            need(bits <= 131072, "SERIALIZED_RATIONAL_BIT_BOUND")
            estimated = ((abs(v.numerator).bit_length()+v.denominator.bit_length())*30103)//100000+80
            remaining[0] -= estimated
            need(remaining[0] >= 0, "SERIALIZED_RATIONAL_FILE_BOUND")
            return {"numerator": str(v.numerator), "denominator": str(v.denominator)}
        if type(v) is dict:
            need(all(type(k) is str for k in v), "STRING_JSON_KEYS")
            return {k: convert(x) for k, x in v.items()}
        if type(v) in (list, tuple):
            return [convert(x) for x in v]
        need(v is None or type(v) in (str, int, bool, float), "WIRE_VALUE_TYPE")
        return v
    raw = (json.dumps(convert(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)+"\n").encode()
    need(len(raw) <= FILE_CAP, "OUTPUT_FILE_CAP")
    return raw

def put(path, raw):
    need(type(raw) is bytes and len(raw) <= FILE_CAP, "OUTPUT_RAW_BOUND")
    p = pathlib.Path(path)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view); need(n > 0, "COMPLETE_WRITE"); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    dirsync(p.parent)
    need(regular(p) == raw, "DURABLE_READBACK")
    return identity(raw)

def inventory(root):
    rows, size = [], 0
    for p in sorted(pathlib.Path(root).rglob("*")):
        need(not p.is_symlink(), "NO_OUTPUT_SYMLINK")
        if p.is_dir():
            continue
        d = regular(p, cap=FILE_CAP, keep=False)
        size += d["bytes"]
        rows.append({"path": str(p.relative_to(root)), **d})
        need(len(rows) <= FILE_COUNT and size <= TREE_CAP, "COMPLETE_OUTPUT_TREE_CAP")
    return {"files": rows, "bytes": size, "count": len(rows)}

def source_identity(freeze_sha):
    need(type(freeze_sha) is str and re.fullmatch("[0-9a-f]{64}", freeze_sha), "FREEZE_SHA")
    raw = regular(ROOT/"SOURCE_FREEZE.json")
    need(identity(raw)["sha256"] == freeze_sha, "SOURCE_FREEZE_PIN")
    doc = json_load(raw)
    need(doc["schema"] == "hepta.train30.signed12.execution-freeze.v1"
         and doc["execution_id"] == KEY and doc["scientific_execution_admitted"] is False,
         "EXECUTION_SOURCE_FREEZE_SCHEMA")
    rows, names = [], set()
    for item in doc["files"]:
        name = item["path"]
        pp = pathlib.PurePosixPath(name)
        need(type(name) is str and not pp.is_absolute() and ".." not in pp.parts
             and str(pp) == name and name not in names, "SOURCE_MEMBER_PATH")
        names.add(name)
        wanted = {"bytes": item["bytes"], "sha256": item["sha256"]}
        got = regular(ROOT/name, wanted, keep=False)
        rows.append({"path": name, **got})
    py = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py")
          if not any(x in p.relative_to(ROOT).parts for x in
                     ("metadata_once", "actual_once", "metadata_outer_once", "science_outer_once"))}
    need(py == {n for n in names if n.endswith(".py")}, "EXACT_PYTHON_SOURCE_CLOSURE")
    return {"source_freeze": identity(raw), "files": sorted(rows, key=lambda x: x["path"])}

def runtime_identity():
    files, nonfiles = {}, []
    for name, module in sorted(sys.modules.items()):
        if name == "__main__" or name == "owner_common" or name == "source" or name.startswith("source."):
            continue
        path = getattr(module, "__file__", None)
        origin = getattr(getattr(module, "__spec__", None), "origin", None)
        if path:
            p = pathlib.Path(path).resolve(strict=True)
            files[str(p)] = None
        else:
            nonfiles.append({"name": name, "type": type(module).__name__, "origin": origin})
    files[str(pathlib.Path(sys.executable).resolve(strict=True))] = None
    with open("/proc/self/maps", "r", encoding="ascii") as f:
        text = f.read(2*MIB+1)
    need(len(text) <= 2*MIB, "MAPS_BOUND")
    for line in text.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/"):
            need(not fields[5].endswith(" (deleted)"), "NO_DELETED_RUNTIME_MAP")
            files[str(pathlib.Path(fields[5]).resolve(strict=True))] = None
    need(len(files) <= 256, "RUNTIME_FILE_COUNT")
    bound, total = [], 0
    for path in sorted(files):
        d = regular(pathlib.Path(path), cap=32*MIB, keep=False)
        total += d["bytes"]; need(total <= 128*MIB, "RUNTIME_TOTAL_BOUND")
        bound.append({"path": path, **d})
    return {"schema": "hepta.train30.signed12.runtime-identity.v1", "python": sys.version,
            "executable": str(pathlib.Path(sys.executable).resolve(strict=True)),
            "files": bound, "nonfile_modules": nonfiles,
            "source_modules_excluded_but_separately_frozen": ["__main__", "owner_common", "source", "source.*"],
            "full_host_image_identity_claimed": False}

class Evidence:
    """Reserve bytes before IO; only full fsync/readback rows count durable."""
    def __init__(self, out):
        self.out = pathlib.Path(out)
        self.bytes_reserved = 0
        self.files_reserved = 0
        self.events_attempted = self.events_durable = 0
        self.segment = -1
        self.fd = None
        self.segment_bytes = 0
        self.poisoned = False

    def reserve(self, n):
        need(type(n) is int and n >= 0 and self.bytes_reserved+n <= 12*MIB,
             "PREFIX_RESERVED_BYTE_CAP")
        self.bytes_reserved += n

    def save(self, name, value):
        need(re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name), "FLAT_EVIDENCE_NAME")
        raw = wire(value)
        self.reserve(len(raw))
        self.files_reserved += 1
        need(self.files_reserved <= 112, "PREFIX_FILE_COUNT")
        return put(self.out/name, raw)

    def emit(self, event, value):
        need(not self.poisoned and self.events_attempted < 512, "JOURNAL_NOT_REENTERED_AND_BOUND")
        self.events_attempted += 1
        raw = wire({"ordinal": self.events_attempted, "event": event, "payload": value})
        need(len(raw) <= 2*MIB, "JOURNAL_RECORD_BOUND")
        self.reserve(len(raw))
        try:
            if self.fd is None or self.segment_bytes+len(raw) > 2*MIB:
                if self.fd is not None:
                    os.fsync(self.fd); os.close(self.fd); self.fd = None
                self.segment += 1; self.segment_bytes = 0
                self.files_reserved += 1
                need(self.files_reserved <= 112, "PREFIX_FILE_COUNT")
                p = self.out/("JOURNAL.%03d.private.jsonl" % self.segment)
                self.fd = os.open(p, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                dirsync(self.out)
            start = self.segment_bytes
            view = memoryview(raw)
            while view:
                n = os.write(self.fd, view); need(n > 0, "JOURNAL_FULL_WRITE"); view = view[n:]
            os.fsync(self.fd)
            seen = os.pread(self.fd, len(raw), start)
            need(seen == raw, "JOURNAL_PREFIX_READBACK")
            self.segment_bytes += len(raw)
            self.events_durable += 1
        except BaseException:
            self.poisoned = True
            raise

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                if not self.poisoned:
                    os.fsync(fd)
            finally:
                os.close(fd)

    def counts(self):
        return {"events_attempted": self.events_attempted, "events_durable": self.events_durable,
                "bytes_reserved_before_IO": self.bytes_reserved, "files_reserved": self.files_reserved,
                "last_segment": self.segment, "journal_poisoned": self.poisoned,
                "attempted_not_complete_prefix_rows": self.events_attempted-self.events_durable}

def loaded_target_closure(source_before):
    expected = {str(ROOT/r["path"]): r for r in source_before["files"] if r["path"].endswith(".py")}
    got = []
    for name, module in sorted(sys.modules.items()):
        if name == "source" or name.startswith("source."):
            p = str(pathlib.Path(module.__file__).resolve(strict=True))
            need(p in expected, "TARGET_MODULE_BOUND_TO_FROZEN_SOURCE")
            got.append({"module": name, "source_path": expected[p]["path"]})
    need(len(got) == 6, "EXACT_SIX_TARGET_MODULES")
    return got

def full_task_output_inventory():
    rows, total, count = [], 0, 0
    for dirname in ("metadata_once", "actual_once", "metadata_outer_once", "science_outer_once"):
        path = ROOT/dirname
        if path.exists():
            item = inventory(path)
            total += item["bytes"]; count += item["count"]
            rows.extend({"path": dirname+"/"+r["path"], "bytes": r["bytes"], "sha256": r["sha256"]}
                        for r in item["files"])
    need(total <= TREE_CAP and count <= FILE_COUNT, "ALL_PHASES_FINAL_EVIDENCE_BOUND")
    return {"files": rows, "bytes": total, "count": count}

def source_after(before):
    rows = []
    for item in before["files"]:
        got = regular(ROOT/item["path"], keep=False)
        rows.append({"path": item["path"], **got})
    return {"source_freeze": regular(ROOT/"SOURCE_FREEZE.json", keep=False),
            "files": rows}
