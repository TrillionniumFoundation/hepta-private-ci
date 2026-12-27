"""Bounded identity, output and same-byte module loading for this research only."""
import gzip
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types
from fractions import Fraction


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked_file(path, expected, maximum=16 << 20):
    path = Path(path)
    require(type(expected) is dict and set(expected) == {"bytes", "sha256"}
            and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= maximum
            and type(expected["sha256"]) is str and len(expected["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in expected["sha256"]), "PIN_SCHEMA")
    require(path.is_absolute() and path.resolve(strict=True) == path, "CANONICAL_READ_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= maximum, "REGULAR_BOUNDED_SOURCE")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "SOURCE_CHANGED_DURING_READ")
    require(pin(raw) == expected, "SOURCE_BYTE_IDENTITY: " + path.name)
    return raw


def checked_tree(here, freeze, keep=False):
    contents, identities = {}, {}
    for entry in freeze["members"]:
        name = entry["path"]
        require(type(name) is str and not Path(name).is_absolute()
                and ".." not in Path(name).parts and name not in identities, "FREEZE_PATH")
        expected = {k: entry[k] for k in ("bytes", "sha256")}
        raw = checked_file(here / name, expected, maximum=2 << 20)
        identities[name] = pin(raw)
        if keep:
            contents[name] = raw
    return identities, contents


def load_checked_module(name, raw, path):
    require(name not in sys.modules, "FRESH_RESEARCH_MODULE")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def wire(value):
    if type(value) is Fraction:
        return str(value)
    if type(value) in (dict, Counter):
        return {str(k): wire(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [wire(v) for v in value]
    require(value is None or type(value) in (str, int, bool, float), "JSON_WIRE_TYPE")
    return value


def json_bytes(value):
    return (json.dumps(wire(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def verify_python(expected):
    executable = Path(sys.executable).resolve(strict=True)
    require(str(executable) == expected["executable"]
            and sys.executable == expected["command_executable"]
            and sys.version == expected["python_version"]
            and sys.implementation.name == expected["implementation"], "PINNED_PYTHON_IDENTITY")
    checked_file(executable, expected["executable_identity"])
    actual = {k: getattr(sys.float_info, k) for k in ("radix", "mant_dig", "min_exp", "max_exp", "rounds")}
    require(json_bytes(actual) == json_bytes(expected["float_info"]), "BINARY64_SOURCE_WORD_FORMAT")
    return {"python": sys.version, "executable": str(executable),
            "identity": expected["executable_identity"], "float_info": actual}


class Artifacts:
    def __init__(self, root, total=128 << 20, per_file=32 << 20):
        self.root, self.total, self.per_file = root, total, per_file
        self.used, self.files, self.journal_size = 0, {}, 0
        self.gzip_raw_bytes = 0
        self.journal = (root / "PROGRESS.jsonl").open("xb")

    def _charge(self, count, current):
        require(current + count <= self.per_file and self.used + count <= self.total - (64 << 10),
                "OUTPUT_BYTE_CAP")
        self.used += count

    def put(self, name, raw):
        require(type(raw) is bytes and name not in self.files, "CREATE_ONLY_ARTIFACT")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._charge(len(raw), 0)
        with path.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        identity = pin(raw)
        self.files[name] = identity
        return identity

    def put_json(self, name, value):
        return self.put(name, json_bytes(value))

    def get(self, name):
        return checked_file(self.root / name, self.files[name], self.per_file)

    def progress(self, value):
        raw = json_bytes(value)
        self._charge(len(raw), self.journal_size)
        self.journal.write(raw); self.journal.flush(); os.fsync(self.journal.fileno())
        self.journal_size += len(raw)

    def gzip_lines(self, name, rows):
        require(name not in self.files, "CREATE_ONLY_GZIP")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        owner, current = self, 0
        class Sink:
            def __init__(self, stream):
                self.stream = stream
            def write(self, raw):
                nonlocal current
                owner._charge(len(raw), current)
                self.stream.write(raw); current += len(raw)
                return len(raw)
            def flush(self):
                self.stream.flush()
        uncompressed = 0
        with path.open("xb") as stream:
            with gzip.GzipFile(filename="", mode="wb", fileobj=Sink(stream), mtime=0) as compressed:
                for row in rows:
                    raw = json_bytes(row)
                    uncompressed += len(raw)
                    self.gzip_raw_bytes += len(raw)
                    require(uncompressed <= 128 << 20, "GZIP_MEMBER_EXPANSION_CAP")
                    compressed.write(raw)
            stream.flush(); os.fsync(stream.fileno())
        raw = path.read_bytes()
        require(len(raw) == current, "GZIP_WRITTEN_LENGTH")
        self.files[name] = pin(raw)
        return {**self.files[name], "uncompressed_bytes": uncompressed}

    def finish(self):
        self.journal.close()
        self.files["PROGRESS.jsonl"] = pin((self.root / "PROGRESS.jsonl").read_bytes())
        observed = {}
        for path in sorted(self.root.rglob("*")):
            if path.is_file():
                require(not path.is_symlink(), "OUTPUT_SYMLINK")
                observed[str(path.relative_to(self.root))] = pin(path.read_bytes())
        require(sum(v["bytes"] for v in observed.values()) <= self.total - (32 << 10),
                "ACTUAL_OUTPUT_TOTAL_CAP")
        return observed


class SavedTrainInputs:
    """384 original direct files, pinned to the previously checked archive manifest."""
    def __init__(self, contract, counts):
        self.contract, self.counts = contract, counts
        self.root = Path(contract["direct_train_root"])
        require(self.root.is_absolute() and self.root.resolve(strict=True) == self.root,
                "DIRECT_TRAIN_ROOT")
        expected = {f"phases/train/worlds/{i:04d}.{ext}" for i in range(128)
                    for ext in ("json.gz", "fees.json", "npz")}
        require(set(contract["train_members"]) == expected
                and contract["world_ids"] == [f"{i:04d}" for i in range(128)],
                "FIXED_128_TRAIN_MEMBER_ALLOWLIST")

    def read(self, name):
        require(name in self.contract["train_members"], "TRAIN_READ_ALLOWLIST")
        relative = name.removeprefix("phases/train/")
        raw = checked_file(self.root / relative, self.contract["train_members"][name])
        self.counts["train_file_reads"] += 1
        self.counts["train_bytes_hashed"] += len(raw)
        return raw

    def check_all(self):
        result = {}
        for name in sorted(self.contract["train_members"]):
            result[name] = pin(self.read(name))
        return result

    def world(self, identifier, parser, work_counts):
        require(identifier in self.contract["world_ids"], "PREDECLARED_WORLD")
        prefix = "phases/train/worlds/" + identifier
        blobs = [self.read(prefix + "." + ext) for ext in ("json.gz", "fees.json", "npz")]
        return parser.load_world(*blobs, work_counts)
