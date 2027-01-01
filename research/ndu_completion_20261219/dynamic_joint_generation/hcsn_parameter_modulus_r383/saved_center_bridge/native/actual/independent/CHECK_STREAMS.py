"""Read-only native-journal validation and complete lossless evidence retention."""
import gzip
import hashlib
import io
import json
import math
import os
import resource
import stat
import struct
import sys
import tarfile
import time
from fractions import Fraction
from pathlib import Path

BLOCK = 65536
PART = 4194304
ARCHIVE_CAP = 134217728
ROOT_CAP = 402653184
EPSILON = Fraction(4722366482869645, 1 << 72)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def meta(st):
    return tuple(getattr(st, k) for k in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns"))


def synced_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, data):
    need(len(data) <= PART, "individual retained file exceeds 4 MiB")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    synced_directory(path.parent)
    return {"path": str(path), **pin(data)}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class CheckedFile:
    def __init__(self, path, expected=None):
        self.path, self.expected = path, expected
        self.before = path.lstat()
        need(stat.S_ISREG(self.before.st_mode) and self.before.st_nlink == 1,
             "regular single-link source required: " + str(path))
        need(self.before.st_uid == os.getuid() and self.before.st_size <= PART,
             "source ownership or file cap")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        self.stream = os.fdopen(fd, "rb")
        need(meta(os.fstat(fd)) == meta(self.before), "source changed during open")
        self.hash, self.total, self.done = hashlib.sha256(), 0, False

    def read(self, amount=-1):
        data = self.stream.read(amount)
        self.hash.update(data)
        self.total += len(data)
        need(self.total <= self.before.st_size, "source grew during read")
        return data

    def finish(self):
        need(not self.done, "file finish twice")
        need(self.read(1) == b"" and self.total == self.before.st_size, "incomplete source read")
        after = os.fstat(self.stream.fileno())
        path_after = self.path.lstat()
        need(meta(self.before) == meta(after) == meta(path_after), "source metadata changed")
        actual = {"bytes": self.total, "sha256": self.hash.hexdigest()}
        need(self.expected is None or actual == self.expected, "full source pin mismatch")
        self.stream.close()
        self.done = True
        return {"path": str(self.path), **actual, "metadata": list(meta(after))}


class JoinedParts(io.RawIOBase):
    def __init__(self, work, parts, inventory):
        super().__init__()
        self.work, self.parts, self.inventory = work, parts, inventory
        self.index, self.current, self.total = 0, None, 0
        self.hash = hashlib.sha256()

    def readable(self):
        return True

    def readinto(self, buffer):
        while True:
            if self.current is None:
                if self.index == len(self.parts):
                    return 0
                p = self.parts[self.index]
                self.current = CheckedFile(self.work / p["name"], {
                    "bytes": p["bytes"], "sha256": p["sha256"]})
            data = self.current.read(len(buffer))
            if data:
                buffer[:len(data)] = data
                self.hash.update(data)
                self.total += len(data)
                return len(data)
            p = self.parts[self.index]
            self.inventory[p["name"]] = self.current.finish()
            self.current = None
            self.index += 1


def exact(value, depth=0):
    need(depth <= 80, "exact-tree depth")
    if type(value) is dict:
        if set(value) == {"numerator_hex", "denominator_hex"}:
            n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
            need(d > 0 and max(n.bit_length(), d.bit_length()) <= 65536, "rational size")
            q = Fraction(n, d)
            need(q.numerator == n and q.denominator == d and hex(n) == value["numerator_hex"]
                 and hex(d) == value["denominator_hex"], "canonical reduced rational")
            return q
        if set(value) == {"bytes_hex"}:
            b = bytes.fromhex(value["bytes_hex"])
            need(b.hex() == value["bytes_hex"], "canonical bytes")
            return b
        if set(value) == {"integer_hex"}:
            n = int(value["integer_hex"], 16)
            need(hex(n) == value["integer_hex"] and n.bit_length() <= 65536, "canonical integer")
            return n
        return {k: exact(v, depth + 1) for k, v in value.items()}
    if type(value) is list:
        return [exact(v, depth + 1) for v in value]
    need(value is None or type(value) in (str, int, bool), "unsupported exact leaf")
    return value


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def load_json(data):
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda x: need(False, "nonfinite JSON constant " + x))


def fraction_text(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def check_adapter(label, data):
    wrapper = exact(load_json(data))
    need(wrapper["status"] == "COMPLETE" and wrapper["invocation_attempted"] is True,
         "complete retained adapter invocation")
    journal = wrapper["candidate_journal"]
    result = journal["result"]
    rows, tubes = journal["rows"], result["local_tubes"]
    need(journal["status"] == "COMPLETE" and len(rows) == len(tubes), "adapter completion")
    need(label == "LOCAL_INPUT_%s_%d" % (wrapper["case_id"], wrapper["radius_index"])
         and wrapper["case_id"] == journal["case_id"] == result["case_id"]
         and wrapper["radius_index"] in (1, 2, 3), "complete adapter label identity")
    expected = {"T0": 25, "T1": 128, "T2": 2}[journal["case_id"]]
    need(len(rows) == expected and journal["new_core_bound_calls"] == 0
         and journal["new_model_calls"] == 0 and journal["new_isqrt_calls"] == 0,
         "adapter original finite work")
    floors, inverses, baseline = [], [], []
    for index, (row, tube) in enumerate(zip(rows, tubes)):
        need(row["status"] == "COMPLETE" and row["ordinal"] == index, "adapter row order")
        raw = tube["anchor_words"]
        need(type(raw) is bytes and len(raw) == 256, "complete anchor")
        values = [v[0] for v in struct.iter_unpack("<d", raw)]
        need(all(math.isfinite(v) for v in values), "finite anchor")
        energy = sum((Fraction.from_float(v) ** 2 for v in values), Fraction(0)) / 32
        lower = tube["anchor_rms_lower"]
        error = tube["baseline_real_to_saved_input_error"]
        inverse = tube["inverse_sigma_upper"]
        radius = error + row["parameter_error"]
        floor = max(Fraction(0), lower - radius)
        sigma2 = EPSILON + floor**2
        need(hashlib.sha256(raw).hexdigest() == row["anchor_sha256"], "anchor digest")
        need(lower >= 0 and lower**2 <= energy == row["saved_anchor_squared_rms"], "RMS lower witness")
        need(error == row["baseline_error"] and radius == row["total_radius"]
             and floor == row["minimum_rms"] and sigma2 == row["sigma_squared_lower"], "tube arithmetic")
        need(0 < inverse <= 1024 and inverse == row["inverse_sigma_upper"]
             and inverse**2 * sigma2 >= 1
             and row["effective_lipschitz"] == min(Fraction(4096), 4*inverse), "root-free inverse witness")
        choice = wrapper["choices"][index]
        need(choice["ordinal"] == index and choice["minimum_rms"] == floor
             and choice["inverse_sigma_upper"] == inverse
             and inverse == (1/floor if floor > Fraction(1, 1024) else Fraction(1024)),
             "actual reciprocal-or-1024 choice")
        floors.append(floor)
        inverses.append(inverse)
        baseline.append(error)
    return {"label": label, "rows": len(rows), "zero_floor_rows": floors.count(Fraction(0)),
            "inverse_1024_rows": inverses.count(Fraction(1024)),
            "min_floor": fraction_text(min(floors)), "max_inverse": fraction_text(max(inverses)),
            "max_baseline_error": fraction_text(max(baseline)), "checks": "all exact rational"}


class SplitOutput:
    def __init__(self, root):
        self.root, self.current, self.current_size = root, None, 0
        self.parts, self.total, self.hash = [], 0, hashlib.sha256()

    def write(self, data):
        need(self.total + len(data) <= ARCHIVE_CAP, "retention archive budget")
        count = len(data)
        while data:
            if self.current is None:
                name = "EVIDENCE.%04d.tar.gzpart" % len(self.parts)
                self.current = os.fdopen(os.open(self.root / name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb")
                self.current_size, self.part_hash = 0, hashlib.sha256()
                self.parts.append({"name": name, "status": "OPEN"})
            piece, data = data[:PART-self.current_size], data[PART-self.current_size:]
            self.current.write(piece)
            self.part_hash.update(piece)
            self.hash.update(piece)
            self.current_size += len(piece)
            self.total += len(piece)
            if self.current_size == PART:
                self.finish_part()
        return count

    def finish_part(self):
        if self.current is not None:
            self.current.flush()
            os.fsync(self.current.fileno())
            self.current.close()
            self.parts[-1].update(status="COMPLETE", bytes=self.current_size,
                                  sha256=self.part_hash.hexdigest())
            self.current = None
            synced_directory(self.root)

    def flush(self):
        if self.current is not None:
            self.current.flush()


def main(spec):
    started = time.monotonic_ns()
    source, destination = Path(spec["source_root"]), Path(spec["destination_root"])
    resource.setrlimit(resource.RLIMIT_CPU, (300, 330))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE, (PART, PART))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    need(source.is_absolute() and not source.is_symlink() and source != destination, "distinct owned roots")
    need(os.statvfs(destination.parent).f_bavail * os.statvfs(destination.parent).f_frsize >= 268435456,
         "256 MiB actual retention free space")
    os.mkdir(destination, 0o700)
    synced_directory(destination.parent)
    save(destination / "CHECKER.original.py", spec["checker_source"].encode())
    save(destination / "REQUEST.original.json", json_bytes(spec))
    report = {"schema": "native14-stream-validation-v1", "status": "STARTED", "streams": [],
              "adapters": [], "first_error": None, "new_mathematical_source_calls": 0,
              "new_model_calls": 0, "provider_calls": 0, "old_job_replayed": False}
    try:
        expected = spec["files"]
        actual = sorted(str(p.relative_to(source)) for p in source.rglob("*") if p.is_file())
        need(actual == sorted(expected) and len(actual) <= 180, "complete declared evidence inventory")
        need(sum(p["bytes"] for p in expected.values()) <= ROOT_CAP, "full source-root byte cap")
        for name, wanted in spec["required_reports"].items():
            f = CheckedFile(source / name, wanted)
            data = f.read()
            f.finish()
            need(load_json(data)["status"] == "PASS", "native report acceptance")
        physical = {}
        for receipt in spec["streams"]:
            label = receipt["label"]
            joined = JoinedParts(source / "work", receipt["parts"], physical)
            digest, total, small = hashlib.sha256(), 0, bytearray()
            keep_small = not label.startswith("CASE_")
            with io.BufferedReader(joined, BLOCK) as buffered:
                with gzip.GzipFile(fileobj=buffered, mode="rb") as decoder:
                    while True:
                        data = decoder.read(BLOCK)
                        if not data:
                            break
                        total += len(data)
                        need(total <= receipt["logical_bytes"], "logical stream overflow")
                        digest.update(data)
                        if keep_small:
                            small.extend(data)
                            need(len(small) <= 1048576, "small journal cap")
                need(buffered.read(1) == b"", "complete physical stream consumption")
            need(total == receipt["logical_bytes"] and digest.hexdigest() == receipt["logical_sha256"],
                 "independent gzip logical pin")
            need(joined.total == receipt["physical_bytes"] and joined.hash.hexdigest() == receipt["physical_sha256"],
                 "complete concatenated physical pin")
            row = {"label": label, "logical_bytes": total, "logical_sha256": digest.hexdigest(),
                   "physical_bytes": joined.total, "parts": len(receipt["parts"]), "status": "PASS"}
            if keep_small:
                row["decoded_file"] = save(destination / (label + ".original.json"), bytes(small))
                if label.startswith("LOCAL_INPUT_"):
                    report["adapters"].append(check_adapter(label, small))
            report["streams"].append(row)
        need(len(report["streams"]) == 14 and len(report["adapters"]) == 9
             and sum(a["rows"] for a in report["adapters"]) == 465, "complete original finite menu")
        archive, archive_members = SplitOutput(destination), []
        with gzip.GzipFile(fileobj=archive, mode="wb", compresslevel=6, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|") as tar:
                for name in actual:
                    f = CheckedFile(source / name, expected[name])
                    item = tarfile.TarInfo(name)
                    item.size, item.mode, item.mtime = expected[name]["bytes"], 0o600, 0
                    tar.addfile(item, f)
                    archive_members.append({"name": name, **f.finish()})
        archive.finish_part()
        report.update(status="PASS", complete_original_files=len(archive_members),
            complete_original_bytes=sum(x["bytes"] for x in archive_members),
            all_archive_members=archive_members, archive_parts=archive.parts,
            archive_bytes=archive.total, archive_sha256=archive.hash.hexdigest(),
            independent_stdlib_gzip_validated=True, mathematical_semantics_not_reexecuted=True)
    except BaseException as error:
        report.update(status="FAILED", first_error={"type": type(error).__name__, "message": str(error)})
    report["wall_ns"] = time.monotonic_ns() - started
    result = save(destination / "RESULT.private.json", json_bytes(report))
    print(json.dumps({"status": report["status"], "result": result, "first_error": report["first_error"]}), flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(load_json(sys.stdin.buffer.read(1048577))))
