"""Bounded lossless JSON evidence for the reset qualification; no MP import.

A scalar MP tuple is authoritative; decimal displays are not substituted for it.
Only completed published records are promised after a hard stop. A current
temporary file or an in-memory row is retained as partial, not admitted.
"""
from fractions import Fraction
from pathlib import Path, PurePosixPath
import hashlib
import json
import math
import os
import stat

SCHEMA = "hcsn-reset-kernel-evidence-v1"
TOTAL_CAP = 16 * 1024**2
FINAL_RESERVE = 128 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lossless(value, *, check_time, visited=None):
    """No source evaluation and no conversion of MP values through float."""
    if visited is None:
        visited = [0]
    visited[0] += 1
    if visited[0] % 256 == 0:
        check_time()
    kind = type(value)
    if value is None or kind in (bool, int, str):
        return value
    if kind is float:
        require(math.isfinite(value), "nonfinite system timing")
        return value
    if kind is Fraction:
        return {"exact_rational": [str(value.numerator), str(value.denominator)]}
    if hasattr(value, "_mpf_"):
        parts = value._mpf_
        require(type(parts) is tuple and len(parts) == 4
                and all(type(v) is int for v in parts), "canonical pure-Python MP tuple required")
        sign, mantissa, exponent, bitcount = parts
        require(sign in (0, 1) and mantissa >= 0, "MP sign/mantissa")
        if bitcount < 0:
            # Preserve diagnostic nonfinite values without calling them accepted.
            require(mantissa == 0, "nonfinite MP representation")
            return {"mp_special_raw": list(parts),
                    "accepted_numerical_value": False}
        if mantissa == 0:
            require(parts == (0, 0, 0, 0), "noncanonical MP zero")
        else:
            require(mantissa & 1 and bitcount == mantissa.bit_length(), "noncanonical MP mantissa")
        return {"mp": [sign, format(mantissa, "x"), exponent, bitcount]}
    if kind in (tuple, list):
        return [lossless(v, check_time=check_time, visited=visited) for v in value]
    if kind is dict:
        require(all(type(k) is str for k in value), "string evidence keys required")
        return {k: lossless(v, check_time=check_time, visited=visited) for k, v in value.items()}
    raise TypeError("unsupported evidence value: " + kind.__name__)


def json_bytes(value, *, check_time):
    check_time()
    converted = lossless(value, check_time=check_time)
    raw = (json.dumps(converted, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    check_time()
    return raw


def safe_relative(name):
    require(type(name) is str and name, "relative evidence path required")
    path = PurePosixPath(name)
    require(not path.is_absolute() and path.parts and all(p not in ("", ".", "..") for p in path.parts),
            "unsafe evidence path")
    require(str(path) == name and len(path.parts) <= 2, "noncanonical evidence path")
    require(path.parts[0] == "records" if len(path.parts) == 2 else True, "unknown evidence subdirectory")
    require(all(len(p) <= 120 and all(c.isalnum() or c in "_.-" for c in p) for p in path.parts),
            "unsupported evidence filename")
    return path


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class Evidence:
    def __init__(self, root, *, check_time, cap_bytes=TOTAL_CAP):
        require(type(cap_bytes) is int and cap_bytes == TOTAL_CAP, "fixed physical output cap")
        self.root = Path(root)
        require(self.root.is_absolute() and ".." not in self.root.parts, "absolute owned evidence root")
        require(self.root.parent.resolve(strict=True) == self.root.parent, "canonical parent directory")
        check_time()
        os.mkdir(self.root, 0o700)
        fsync_directory(self.root.parent)
        os.mkdir(self.root / "records", 0o700)
        fsync_directory(self.root)
        self.cap = cap_bytes
        self.files = []
        self.pending = {}
        self.names = set()
        self.sequence = 0
        self.check_time = check_time

    @property
    def total_bytes(self):
        return sum(row["bytes"] for row in self.files)

    @property
    def charged_bytes(self):
        # A pending reservation is never refunded on an uncertain/error path.
        return self.total_bytes + sum(row["charged_bytes"] for row in self.pending.values())

    def publish(self, name, value, *, final=False, check_time=None):
        check = self.check_time if check_time is None else check_time
        check()
        relative = safe_relative(name)
        require(name not in self.names and name not in self.pending,
                "immutable record name already published or pending; do not retry")
        raw = json_bytes(value, check_time=check)
        limit = self.cap if final else self.cap - FINAL_RESERVE
        # Reserve both directory-entry lengths before any file is created.
        # This also covers the brief two-hard-link state, even though its blocks
        # are shared. Release one copy only after successful unlink.
        require(self.charged_bytes + 2 * len(raw) <= limit, "physical output cap/reserve reached")
        target = self.root.joinpath(*relative.parts)
        require(target.parent.resolve(strict=True) == target.parent, "canonical target parent")
        temporary = target.parent / ("." + target.name + ".partial_" + str(self.sequence))
        self.sequence += 1
        pending = {"path": name, "temporary_path": temporary.relative_to(self.root).as_posix(),
                   "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                   "charged_bytes": 2 * len(raw), "open_attempted": True,
                   "opened": False, "write_fsynced": False, "link_attempted": False,
                   "link_completed": False, "unlink_attempted": False,
                   "unlink_completed": False, "directory_fsynced": False}
        self.pending[name] = pending
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        pending["opened"] = True
        # No deletion on error. An unlisted .partial remains honest partial evidence.
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        pending["write_fsynced"] = True
        check()
        pending["link_attempted"] = True
        os.link(temporary, target, follow_symlinks=False)  # refuses an existing target
        pending["link_completed"] = True
        pending["unlink_attempted"] = True
        os.unlink(temporary)
        pending["unlink_completed"] = True
        pending["charged_bytes"] = len(raw)  # proved successful unlink, not an error refund
        fsync_directory(target.parent)
        pending["directory_fsynced"] = True
        check()
        info = target.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == len(raw),
                "published record identity")
        pin = {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.files.append(pin)
        self.names.add(name)
        # Append before removing the reservation: an interruption can only
        # overcharge, never undercharge the actual published/pending bytes.
        self.pending.pop(name)
        return dict(pin)

    def snapshot(self):
        return {"schema": SCHEMA, "files": [dict(v) for v in self.files],
                "published_file_count": len(self.files), "published_bytes": self.total_bytes,
                "charged_bytes_upper_bound": self.charged_bytes,
                "pending_writes": [dict(v) for v in self.pending.values()],
                "reservation_scope": "conservative path-byte upper bound including unfinished/two-link publication",
                "physical_cap_bytes": self.cap,
                "format": "canonical MP tuple sign, hexadecimal mantissa, exponent, bitcount; Fraction exact pair",
                "current_unpublished_arrays_or_quadrature_nodes_may_be_lost": True,
                "constructor_failure_cleanup_not_claimed": False}

    def verify_published(self, *, check_time):
        """Read/hash existing records; no MP decoding or numerical evaluation."""
        require(not self.pending, "unfinished evidence publication")
        expected = {v["path"]: v for v in self.files}
        actual = set()
        for directory, subdirectories, files in os.walk(self.root, followlinks=False):
            check_time()
            for name in subdirectories:
                p = Path(directory) / name
                require(not p.is_symlink() and p.is_dir(), "unexpected directory")
            for name in files:
                path = Path(directory) / name
                relative = path.relative_to(self.root).as_posix()
                actual.add(relative)
                require(relative in expected, "unlisted or unfinished evidence file")
                info = path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "evidence regular single-link file")
                row = expected[relative]
                require(info.st_size == row["bytes"], "evidence size changed")
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(65536), b""):
                        check_time()
                        digest.update(block)
                require(digest.hexdigest() == row["sha256"], "evidence hash changed")
        require(actual == set(expected), "evidence inventory changed")
        check_time()
        return {"passed": True, "file_count": len(actual), "bytes": self.total_bytes,
                "charged_bytes_upper_bound": self.charged_bytes, "pending_writes": 0}
