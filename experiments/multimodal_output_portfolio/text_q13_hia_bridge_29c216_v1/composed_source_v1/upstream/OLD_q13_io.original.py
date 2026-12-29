"""Bounded, create-only retained returns for the one authorized Q13 run."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import stat
import struct
import traceback

MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_FILES = 4096
FAILURE_RESERVE = 1024 * 1024


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def project(x):
    if type(x) is Fraction:
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if x is None or type(x) in (str, int, bool):
        return x
    if type(x) is float:
        return {"saved_f64le": struct.pack("<d", x).hex()}
    if type(x) is bytes:
        return {"bytes_hex": x.hex()}
    if type(x) is list:
        return [project(y) for y in x]
    if type(x) is tuple:
        return {"python_type": "tuple", "items": [project(y) for y in x]}
    if type(x) is dict and all(type(k) is str for k in x):
        return {k: project(v) for k, v in x.items()}
    raise TypeError("unsupported retained type: " + type(x).__name__)


def encoded(x):
    return (json.dumps(project(x), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def pairs_unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON object key")
        d[k] = v
    return d


def load_json(raw):
    def bad_constant(x):
        raise ValueError("nonstandard JSON constant: " + x)
    return json.loads(raw, object_pairs_hook=pairs_unique, parse_constant=bad_constant)


def fraction_record(x):
    if type(x) is not dict or set(x) != {"numerator", "denominator"}:
        raise TypeError("saved Fraction record required")
    if type(x["numerator"]) is not str or type(x["denominator"]) is not str:
        raise TypeError("saved Fraction has decimal-string numerator/denominator")
    n, d = int(x["numerator"]), int(x["denominator"])
    if d <= 0 or str(n) != x["numerator"] or str(d) != x["denominator"]:
        raise ValueError("noncanonical saved Fraction")
    f = Fraction(n, d)
    if f.numerator != n or f.denominator != d:
        raise ValueError("saved Fraction must already be reduced")
    return f


def safe_relative(name):
    if type(name) is not str or not name or "\\" in name:
        raise ValueError("relative POSIX path required")
    p = Path(name)
    if p.is_absolute() or any(x in ("", ".", "..") for x in name.split("/")):
        raise ValueError("unsafe relative path")
    return p


def read_regular(path, cap=MAX_FILE):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
        raise ValueError("regular bounded file required: " + str(path))
    raw = path.read_bytes()
    if len(raw) != st.st_size:
        raise ValueError("file length changed while reading")
    return raw


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        sync_dir(self.root.parent)
        self.members = []
        self.total = 0
        self.requests = 0
        self.returns = 0
        self.failed_calls = 0
        self.passed_checks = 0
        self.failed_checks = 0
        self.last = None

    def save(self, name, value, *, raw=False, critical=False):
        p = safe_relative(name)
        if len(p.parts) != 1:
            raise ValueError("retained returns use a flat namespace")
        data = value if raw else encoded(value)
        if type(data) is not bytes:
            raise TypeError("raw return must be bytes")
        ceiling = MAX_TOTAL if critical else MAX_TOTAL - FAILURE_RESERVE
        if len(data) > MAX_FILE or self.total + len(data) > ceiling or len(self.members) >= MAX_FILES:
            raise ValueError("fixed output budget exhausted")
        path = self.root / p
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        sync_dir(self.root)
        if path.read_bytes() != data:
            raise IOError("retained full-byte readback failed")
        record = {"path": name, **identity(data)}
        self.members.append(record)
        self.total += len(data)
        return record

    def invoke(self, label, request, fn):
        seq = self.requests
        stem = "CALL_%04d_%s" % (seq, label)
        self.save(stem + ".REQUEST.json", request)
        self.requests += 1
        progress = {"stage": "entered"}
        self.last = {"sequence": seq, "label": label, "progress": progress}
        try:
            value = fn(progress)
        except BaseException as e:
            self.failed_calls += 1
            self.save(stem + ".FAILED.json", {"type": type(e).__name__, "message": str(e),
                      "traceback": traceback.format_exc(), "progress": progress}, critical=True)
            raise
        returned = self.save(stem + ".RETURN.json", value)
        self.returns += 1
        # Full value is durable before any postcondition is tested.
        checks = value.get("checks", {})
        if type(checks) is not dict or not checks or any(type(x) is not bool for x in checks.values()):
            raise TypeError("returned checks must be a nonempty bool mapping")
        self.save(stem + ".CHECKS.json", {"return": returned, "checks": checks,
                  "all_passed": all(checks.values())})
        self.passed_checks += sum(checks.values())
        self.failed_checks += len(checks) - sum(checks.values())
        if not all(checks.values()):
            raise ValueError("post-return check failed: " + label)
        return value, returned

    def counts(self):
        return {"requests": self.requests, "returns": self.returns,
                "failed_calls": self.failed_calls, "passed_checks": self.passed_checks,
                "failed_checks": self.failed_checks, "retained_files": len(self.members),
                "retained_bytes": self.total}


def package_inventory(root):
    manifest_raw = read_regular(root / "SOURCE_MANIFEST.json")
    manifest = load_json(manifest_raw)
    if manifest["schema"] != "ndu.text-q13-hia.source-manifest.v1":
        raise ValueError("exact package manifest schema")
    seen, rows = set(), []
    for m in manifest["members"]:
        rel = str(safe_relative(m["path"]))
        if rel in seen:
            raise ValueError("duplicate manifest member")
        seen.add(rel)
        raw = read_regular(root / rel)
        pin = identity(raw)
        if pin != {k: m[k] for k in ("bytes", "sha256")}:
            raise ValueError("frozen package member differs: " + rel)
        rows.append({"path": rel, **pin})
    if len(rows) > 128 or sum(x["bytes"] for x in rows) > 8 * 1024 * 1024:
        raise ValueError("fixed source/input package budget")
    return {"source_manifest": identity(manifest_raw), "members": rows}
