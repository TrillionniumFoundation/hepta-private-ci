"""Strict stdlib readers for the frozen teacher artifact, never original code."""
import ast
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import zipfile

TRIGGER = "RUN_POLICY_ONLY_ACTIONS_20261217.json"
RUN_BLOB = "4033b5eb92606807133bfeeba7edc1174e2b51ca"
INNER_BLOB = "77d10880dba375e7387729e0faef1a70c299142f"
HEAD = "75efa615069a17bffe373022acec822e7348e7e3"
CONTROL = "experiments/multimodal_output_portfolio/control/"
PREFIX = CONTROL + "global_ndu_20261216/policy_only_training/"
EXPERIMENT = "round/experiment/"
PAYLOAD_LIMIT = 272 * 1024**2
JSON_LIMIT = 2 * 1024**2


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def real(word):
        value = float(word)
        need(math.isfinite(value), "nonfinite JSON number")
        return value
    def integer(word):
        need(len(word) <= 128, "JSON integer digit cap")
        return int(word)
    def constant(word):
        raise ValueError("nonstandard JSON constant: " + word)
    return json.loads(raw, object_pairs_hook=pairs, parse_float=real,
                      parse_int=integer, parse_constant=constant)


def bits(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite scalar required")
    return struct.pack("<d", value)


def same_words(left, right):
    return len(left) == len(right) and all(bits(a) == bits(b) for a, b in zip(left, right))


def safe_name(name):
    path = PurePosixPath(name)
    need(isinstance(name, str) and name.isascii() and name and not path.is_absolute()
         and path.as_posix() == name and all(p not in ("", ".", "..") for p in path.parts)
         and "\\" not in name and not any(ord(c) < 32 for c in name), "unsafe member path")
    return name


def stream_identity(stream, size):
    sha = hashlib.sha256()
    git = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
    count = 0
    while True:
        block = stream.read(1024**2)
        if not block:
            break
        count += len(block)
        need(count <= size, "stream exceeded declared size")
        sha.update(block)
        git.update(block)
    need(count == size, "short stream")
    return {"bytes": count, "sha256": sha.hexdigest(), "git_blob": git.hexdigest()}


class Archive:
    def __init__(self, path, expected_sha, expected_bytes, run_id, artifact_id):
        need(re.fullmatch(r"[0-9a-f]{64}", expected_sha) is not None, "external ZIP SHA256 required")
        need(type(expected_bytes) is int and 0 < expected_bytes <= 280 * 1024**2, "ZIP byte cap")
        need(re.fullmatch(r"[1-9][0-9]*", run_id) and re.fullmatch(r"[1-9][0-9]*", artifact_id),
             "external numeric run/artifact identity required")
        requested = Path(path).absolute()
        self.path = requested.resolve(strict=True)
        need(requested == self.path and not requested.is_symlink(), "canonical non-symlink input ZIP")
        info = self.path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_size == expected_bytes, "ordinary exact-size ZIP required")
        self.file = self.path.open("rb")
        self.before = stream_identity(self.file, expected_bytes)
        need(self.before["sha256"] == expected_sha, "external ZIP SHA mismatch")
        self.file.seek(0)
        self.zip = zipfile.ZipFile(self.file)
        members = self.zip.infolist()
        need(0 < len(members) <= 8192, "ZIP member count")
        self.entries, directories, aliases, seen, total = {}, {}, {}, set(), 0
        for item in members:
            directory = item.is_dir()
            name = safe_name(item.filename[:-1] if directory else item.filename)
            need(item.orig_filename == item.filename and len(item.filename) <= 1024
                 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and item.filename not in seen, "ZIP original name/compression/duplicate")
            seen.add(item.filename)
            kind = stat.S_IFMT(item.external_attr >> 16)
            need(kind in ((0, stat.S_IFDIR) if directory else (0, stat.S_IFREG))
                 and not (item.flag_bits & 1) and (not directory or item.file_size == 0),
                 "only ordinary files or empty directories")
            parts = name.split("/")
            for end in range(1, len(parts) + 1):
                prefix = "/".join(parts[:end])
                need(aliases.setdefault(prefix.casefold(), prefix) == prefix, "casefold path prefix")
            total += item.file_size
            need(total <= PAYLOAD_LIMIT, "expanded artifact payload exceeds original envelope")
            (directories if directory else self.entries)[name] = item
        for name in set(self.entries) | set(directories):
            need(not (name in self.entries and name in directories)
                 and not any("/".join(name.split("/")[:i]) in self.entries
                             for i in range(1, len(name.split("/")))), "file/directory parent collision")
        for item in directories.values():
            need(self.zip.read(item) == b"", "directory payload/CRC")
        manifest = self.json("artifact_manifest.json")
        need(manifest["schema"] == "hepta.policy-only-actions.artifact-inventory.v1"
             and manifest["source_inventory_status"] == "complete_on_runner", "artifact inventory completion/schema")
        need(manifest["expected_zip_members"] == sorted(self.entries)
             and set(self.entries) == set(manifest["files"]) | {"artifact_manifest.json"},
             "exact sorted unique ZIP members differ")
        self.identities = {}
        for name, item in self.entries.items():
            with self.zip.open(item) as stream:
                actual = stream_identity(stream, item.file_size)
            self.identities[name] = actual
            if name != "artifact_manifest.json":
                need(actual == manifest["files"][name], "artifact member identity: " + name)
        need(manifest["total_bytes_excluding_manifest"] ==
             total - self.entries["artifact_manifest.json"].file_size, "manifest total differs")
        self.run = self.json(TRIGGER)
        need(self.identities[TRIGGER]["git_blob"] == RUN_BLOB, "frozen outer RUN differs")
        need(len(self.run["files"]) == self.run["source_count"] == 26
             and sum(x["bytes"] for x in self.run["files"].values()) == 242663, "outer source count/bytes")
        for name, pin in self.run["files"].items():
            need(self.identities.get("source/" + name) == pin, "outer source pin: " + name)
        self.inner = self.json("source/" + PREFIX + "RUN_POLICY_ONLY_ROUND_20261217.json")
        need(self.identities["source/" + PREFIX + "RUN_POLICY_ONLY_ROUND_20261217.json"]["git_blob"]
             == INNER_BLOB and len(self.inner["sources"]) == 15, "inner manifest identity")
        execution = self.json("execution_identity.json")
        need(execution["commit"] == HEAD and execution["run_id"] == run_id
             and execution["attempt"] == "1" and execution["manifest"] == self.identities[TRIGGER],
             "original event/run/attempt identity")
        self.provenance = {"zip": self.before, "run_id": run_id, "attempt": "1",
                           "head": HEAD, "artifact_id_externally_supplied": artifact_id,
                           "member_count": len(members), "file_count": len(self.entries),
                           "validated_empty_directory_count": len(directories), "payload_bytes": total,
                           "remote_status_not_queried": True,
                           "stable_exclusive_input_is_a_caller_precondition": True}

    def raw(self, name, cap=JSON_LIMIT):
        need(name in self.entries and self.entries[name].file_size <= cap, "missing/oversized input: " + name)
        raw = self.zip.read(name)
        need(len(raw) == self.entries[name].file_size, "member length changed")
        return raw

    def json(self, name):
        return decode(self.raw(name))

    def trace(self, name):
        with self.zip.open(name) as stream:
            while True:
                line = stream.readline(131073)
                if not line:
                    return
                need(len(line) <= 131072 and line.endswith(b"\n"), "truncated/oversized trace row")
                yield decode(line)

    def unchanged(self):
        self.file.seek(0)
        need(stream_identity(self.file, self.before["bytes"]) == self.before, "original ZIP changed")

    def close(self):
        self.zip.close()
        self.file.close()


def npz(raw, expected):
    """Only np.savez's plain little-endian f64/i64/bool C arrays; no object/pickle."""
    need(len(raw) <= 8 * 1024**2, "NPZ byte cap")
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == len(expected) and len({x.filename for x in entries}) == len(entries),
             "NPZ member count/duplicates")
        need({x.filename for x in entries} == {x + ".npy" for x in expected}, "NPZ keys differ")
        need(sum(x.file_size for x in entries) <= 8 * 1024**2, "NPZ expanded cap")
        for item in entries:
            need(not (item.flag_bits & 1) and not item.is_dir()
                 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG), "NPZ ordinary member/compression")
            data = archive.read(item)
            need(data[:6] == b"\x93NUMPY" and data[6:8] in (b"\x01\x00", b"\x02\x00"), "NPY version")
            width = 2 if data[6] == 1 else 4
            need(len(data) >= 8 + width, "short NPY header")
            length = int.from_bytes(data[8:8 + width], "little")
            need(length <= 4096 and 8 + width + length <= len(data), "NPY header cap")
            header = ast.literal_eval(data[8 + width:8 + width + length].decode("latin1"))
            need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
                 and header["fortran_order"] is False, "unsupported NPY header")
            name, shape, dtype = item.filename[:-4], header["shape"], header["descr"]
            need(type(shape) is tuple and all(type(d) is int and d > 0 for d in shape)
                 and (shape, dtype) == expected[name], "NPY shape/dtype: " + name)
            need(dtype in ("<f8", "<i8", "|b1"), "unsupported NPY dtype")
            count = math.prod(shape)
            payload = data[8 + width + length:]
            size, code = (1, "B") if dtype == "|b1" else (8, "d" if dtype == "<f8" else "q")
            need(count <= 262144 and len(payload) == count * size, "NPY payload size")
            values = struct.unpack("<" + str(count) + code, payload)
            need(all(math.isfinite(x) for x in values), "nonfinite NPY")
            if dtype == "|b1":
                need(all(x in (0, 1) for x in values), "invalid boolean representation")
            arrays[name] = {"shape": shape, "dtype": dtype, "values": values, "payload": payload}
    return arrays
