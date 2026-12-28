"""Bounded, disk-backed original frontier. No scientific imports or execution."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import shutil
import stat
import struct
import time

MAX_ENTRIES = 8_500_000
MAX_BYTES = 32 * 1024**3
MAX_NAME = 768
MAX_DIRECTORY = 131_200
MAX_JSON_ITEM = 8 * 1024**2
CHUNK = 1024**2
STAT_FIELDS = ("device", "inode", "mode", "uid", "gid", "links", "bytes",
               "mtime_ns", "ctime_ns", "allocated_blocks_512")
STAT = struct.Struct("<10q")
deadline = None


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tick():
    if deadline is not None:
        require(time.monotonic() < deadline, "original collection deadline; no retry")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


DECODER = json.JSONDecoder(object_pairs_hook=unique, parse_constant=lambda s: (
    _ for _ in ()).throw(ValueError(s)))


def decode(raw):
    return DECODER.decode(raw.decode("utf-8") if isinstance(raw, bytes) else raw)


def metadata(path):
    s = Path(path).lstat()
    return dict(zip(STAT_FIELDS, (s.st_dev, s.st_ino, s.st_mode, s.st_uid,
        s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_blocks)))


def pack(meta):
    return STAT.pack(*(meta[k] for k in STAT_FIELDS))


def unpack(raw):
    return dict(zip(STAT_FIELDS, STAT.unpack(raw)))


def read_bytes(path, cap=16 * 1024**2):
    tick()
    path = Path(path)
    before = metadata(path)
    require(stat.S_ISREG(before["mode"]) and before["links"] == 1
            and before["bytes"] <= cap, "bounded independent original: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before["device"], before["inode"]),
                "same opened original")
        raw = stream.read(cap + 1)
    require(len(raw) == before["bytes"] and metadata(path) == before, "original changed during read")
    return raw


def pinned(pin, cap=16 * 1024**2):
    require(set(pin) == {"path", "bytes", "sha256"}, "exact FilePin")
    raw = read_bytes(pin["path"], cap)
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
            "original FilePin mismatch")
    return raw


def put(path, value):
    raw = value if isinstance(value, bytes) else canonical(value)
    tick()
    with open(path, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Lines:
    """Each append is bounded; never retain the complete frontier/manifest."""
    def __init__(self, path, limit):
        self.path, self.limit = Path(path), limit
        self.stream = open(path, "xb", buffering=0)
        self.sha, self.used, self.rows = hashlib.sha256(), 0, 0

    def append(self, value):
        tick()
        raw = canonical(value)
        require(len(raw) <= 2048 and self.used + len(raw) <= self.limit, "bounded JSONL row/output")
        require(self.stream.write(raw) == len(raw), "JSONL short write")
        self.sha.update(raw)
        self.used += len(raw)
        self.rows += 1
        return raw

    def finish(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        return {"path": str(self.path), "bytes": self.used, "sha256": self.sha.hexdigest(),
                "rows": self.rows}


def walk(roots):
    """One bounded directory-name array; no complete tree or symlink following."""
    for label, root in roots.items():
        if not root.exists():
            require(label in {"study", "transport"}, "required original root missing")
            yield label + "/", "absent", {}, root
            continue
        require(root.is_dir() and not root.is_symlink(), "original directory root")
        for directory, dirs, names in os.walk(root, followlinks=False):
            tick()
            require(len(dirs) + len(names) <= MAX_DIRECTORY, "bounded directory fanout")
            dirs.sort()
            names.sort()
            dp = Path(directory)
            rel = dp.relative_to(root).as_posix()
            key = label + "/" + ("" if rel == "." else rel)
            require(key.isascii() and len(key) <= MAX_NAME, "fixed ASCII task path bound")
            dm = metadata(dp)
            require(stat.S_ISDIR(dm["mode"]), "same independent directory")
            yield key, "directory", dm, dp
            for name in dirs:
                require(not (dp / name).is_symlink(), "no original directory aliases")
            for name in names:
                path = dp / name
                key = label + "/" + path.relative_to(root).as_posix()
                require(key.isascii() and len(key) <= MAX_NAME, "fixed ASCII task path bound")
                m = metadata(path)
                if stat.S_ISREG(m["mode"]) and m["links"] == 1:
                    kind = "regular"
                elif label == "transport" and stat.S_ISSOCK(m["mode"]):
                    kind = "socket_metadata_only"
                else:
                    raise ValueError("unreviewed original node: " + str(path))
                yield key, kind, m, path


def census(roots):
    """Planning stat pass only; the indexed next pass is the guarded frontier."""
    n = regular = total = front_bytes = member_allowance = 0
    for key, kind, m, _ in walk(roots):
        n += 1
        require(n <= MAX_ENTRIES, "fixed collection entry capacity")
        front_bytes += len(canonical({"key": key, "kind": kind, "stat": m}))
        if kind == "regular":
            regular += 1
            total += m["bytes"]
            member_allowance += len(key) + 192
            require(total <= MAX_BYTES, "fixed original logical bytes")
    return {"entries": n, "regular_files": regular, "logical_bytes": total,
            "frontier_jsonl_bytes": front_bytes, "member_jsonl_bytes_upper": member_allowance}


class Index:
    def __init__(self, root, roots, planned):
        self.root, self.roots = Path(root), roots
        self.path = self.root / "COLLECTION_WORK.sqlite3"
        require(not self.path.exists(), "new private disk index")
        self.db = sqlite3.connect(self.path)
        self.db.execute("PRAGMA page_size=4096")
        self.db.execute("PRAGMA cache_size=-8192")
        self.db.execute("PRAGMA temp_store=FILE")
        self.db.execute("PRAGMA mmap_size=0")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=FULL")
        self.max_pages = (64 * 1024**2 + 4096 * planned["entries"]) // 4096
        self.db.execute("PRAGMA max_page_count=" + str(self.max_pages))
        self.db.execute("CREATE TABLE entries(k TEXT PRIMARY KEY,kind TEXT,m BLOB,sha TEXT,seen INTEGER DEFAULT 0,verified INTEGER DEFAULT 0) WITHOUT ROWID")
        self.db.execute("CREATE TABLE extra(k TEXT PRIMARY KEY,n INTEGER,sha TEXT,verified INTEGER DEFAULT 0) WITHOUT ROWID")
        self.db.commit()
        self.n = 0

    def path_for(self, key):
        label, rel = key.split("/", 1)
        return self.roots[label] / rel

    def flush(self):
        tick()
        journal = Path(str(self.path) + "-journal")
        if journal.exists():
            require(journal.stat().st_size <= 64 * 1024**2, "bounded SQLite transaction journal")
        temporary = self.root / "sqlite-temporary"
        total = count = 0
        for path in temporary.iterdir():
            count += 1
            require(count <= 64 and path.is_file() and not path.is_symlink(), "private bounded SQLite temp")
            total += path.stat().st_size
        require(total <= 64 * 1024**2, "bounded SQLite temporary bytes")
        require(shutil.disk_usage(self.root).free >= 1024**3, "retain engineering free-disk safety margin")
        self.db.commit()
        tick()

    def initial(self, planned):
        lines = Lines(self.root / "ORIGINAL_FRONTIER.jsonl", planned["frontier_jsonl_bytes"] + 4096)
        n = regular = total = 0
        for key, kind, m, _ in walk(self.roots):
            n += 1
            require(n <= MAX_ENTRIES, "fixed indexed entry capacity")
            if kind == "regular":
                regular += 1
                total += m["bytes"]
            require(total <= MAX_BYTES, "indexed original bytes")
            lines.append({"key": key, "kind": kind, "stat": m})
            self.db.execute("INSERT INTO entries(k,kind,m) VALUES(?,?,?)",
                            (key, kind, None if kind == "absent" else pack(m)))
            if n % 128 == 0:
                self.flush()
        self.flush()
        require((n, regular, total) == (planned["entries"], planned["regular_files"],
                planned["logical_bytes"]), "planning census changed; no automatic retry")
        self.n = n
        return lines.finish()

    def frontier(self, number, expected):
        n = regular = total = 0
        sha = hashlib.sha256()
        for key, kind, m, _ in walk(self.roots):
            n += 1
            require(n <= MAX_ENTRIES, "frontier entry cap")
            original = self.db.execute("SELECT kind,m FROM entries WHERE k=?", (key,)).fetchone()
            require(original == (kind, None if kind == "absent" else pack(m)),
                    "original frontier changed: " + key)
            sha.update(canonical({"key": key, "kind": kind, "stat": m}))
            self.db.execute("UPDATE entries SET seen=? WHERE k=?", (number, key))
            if kind == "regular":
                regular += 1
                total += m["bytes"]
            if n % 128 == 0:
                self.flush()
        self.flush()
        require(n == self.n and not self.db.execute(
            "SELECT 1 FROM entries WHERE seen!=? LIMIT 1", (number,)).fetchone(),
            "original entry was removed")
        require(sha.hexdigest() == expected["sha256"], "identical ordered frontier bytes")
        return {"entries": n, "regular_files": regular, "logical_bytes": total,
                "frontier_sha256": sha.hexdigest(), "unchanged": True}

    def regular(self, label=None):
        query = "SELECT k,m FROM entries WHERE kind='regular'"
        args = ()
        if label is not None:
            query += " AND k>=? AND k<?"
            args = (label + "/", label + "0")
        query += " ORDER BY k"
        for key, raw in self.db.execute(query, args):
            yield key, unpack(raw), self.path_for(key)

    def has(self, key):
        return self.db.execute("SELECT 1 FROM entries WHERE k=? AND kind='regular'", (key,)).fetchone() is not None

    def read(self, path, cap=16 * 1024**2, optional=False):
        path = Path(path)
        key = next((label + "/" + path.relative_to(root).as_posix()
                    for label, root in self.roots.items() if path.is_relative_to(root)), None)
        require(key is not None, "no external FilePin traversal")
        row = self.db.execute("SELECT kind,m FROM entries WHERE k=?", (key,)).fetchone()
        if optional and row is None:
            return None
        require(row is not None and row[0] == "regular" and metadata(path) == unpack(row[1]),
                "same indexed original JSON")
        return decode(read_bytes(path, cap))

    def iter_array(self, path):
        """Bounded decoder for COST_RECORDS: one original object at a time."""
        path = Path(path)
        key = "study/" + path.relative_to(self.roots["study"]).as_posix()
        row = self.db.execute("SELECT m FROM entries WHERE k=? AND kind='regular'", (key,)).fetchone()
        if row is None:
            return
        before = unpack(row[0])
        require(metadata(path) == before and before["bytes"] <= 256 * 1024**2, "bounded original cost array")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            opened = os.fstat(f.fileno())
            require((opened.st_dev, opened.st_ino) == (before["device"], before["inode"]), "same array")
            buf, eof, state = "", False, "start"
            while True:
                tick()
                buf = buf.lstrip()
                if not buf and not eof:
                    buf += f.read(65536)
                    eof = not buf
                    continue
                if state == "start":
                    require(buf.startswith("["), "original JSON array")
                    buf, state = buf[1:], "item_or_end"
                    continue
                if state in {"item_or_end", "item"}:
                    if state == "item_or_end" and buf.startswith("]"):
                        buf, state = buf[1:], "done"
                        continue
                    require(buf.startswith("{") or (not buf and not eof), "original cost object")
                    try:
                        value, end = DECODER.raw_decode(buf)
                    except json.JSONDecodeError:
                        require(not eof and len(buf) <= MAX_JSON_ITEM, "incomplete/oversized original item")
                        chunk = f.read(65536)
                        eof = not chunk
                        buf += chunk
                        continue
                    require(isinstance(value, dict) and end <= MAX_JSON_ITEM, "bounded original row")
                    buf, state = buf[end:], "separator"
                    yield value
                    continue
                if state == "separator":
                    require(buf and buf[0] in ",]", "original array separator")
                    buf, state = buf[1:], "item" if buf[0] == "," else "done"
                    continue
                if state == "done":
                    require(not buf, "no trailing original array data")
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    buf = chunk
            require(metadata(path) == before, "original array changed during read")
