"""Root-only future launch of the fixed synthetic8; never auto retry.

Usage: python source/run_once.py ROOT EXPECTED_SOURCE_MF OUTPUT_ABSOLUTE
Single process, CPU40/45s, AS256MiB, math wall40s + seal15s, raw16MiB,
archive24MiB, total48MiB, stdout<=2048B; minimum free64MiB at admission.
This author has NOT run the program or any candidate function.
"""
from fractions import Fraction
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import zipfile

RAW_CAP = 16 << 20
ARCHIVE_CAP = 24 << 20
FILE_CAP = 2 << 20


def project(value):
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is Fraction:
        return {"$fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) is float:
        return {"$binary64": struct.pack(">d", value).hex()}
    if type(value) is bytes:
        return {"$bytes_base64": base64.b64encode(value).decode("ascii")}
    if type(value) is tuple:
        return {"$tuple": [project(v) for v in value]}
    if type(value) is list:
        return [project(v) for v in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: project(v) for k, v in value.items()}
    raise TypeError("Exact recorded type is unsupported: " + type(value).__name__)


def raw_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(project(value), sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


class Journal:
    def __init__(self, root):
        self.root = root
        self.bytes = 0
        self.sequence = 0
        self.counts = {"requests": 0, "returns": 0, "expected_rejections": 0}
        self.index = []

    def write(self, name, raw):
        if (Path(name).is_absolute() or ".." in Path(name).parts or type(raw) is not bytes
                or len(raw) > FILE_CAP or self.bytes + len(raw) > RAW_CAP):
            raise ValueError("Predeclared retained-byte/name bound")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(raw); out.flush(); os.fsync(out.fileno())
        if path.read_bytes() != raw:
            raise IOError("Complete original readback differs")
        pin = raw_pin(raw)
        self.bytes += len(raw)
        self.index.append({"name": name, **pin})
        return {"durable": True, "file": name, **pin}

    def save(self, name, value):
        return self.write(name, json_bytes(value))

    def call(self, label, function, *args, expect=None, **kwargs):
        self.sequence += 1
        if self.sequence > 33:
            raise ValueError("No unregistered extra qualification request")
        prefix = "returns/%03d_" % self.sequence
        self.save(prefix + "request.json", {"label": label, "args": args, "kwargs": kwargs,
            "expected_exception": None if expect is None else expect.__name__})
        self.counts["requests"] += 1
        try:
            result = function(*args, **kwargs)
        except BaseException as error:
            failure = {"label": label, "type": type(error).__name__, "message": str(error),
                "expected_rejection": expect is not None and isinstance(error, expect)}
            self.save(prefix + "failure.json", failure)
            if not failure["expected_rejection"]:
                raise
            self.counts["expected_rejections"] += 1
            return failure
        self.save(prefix + "return.json", {"label": label, "value": result})
        self.counts["returns"] += 1
        if expect is not None:
            raise AssertionError("Expected rejection did not occur: " + label)
        return result


def read_sources(root, expected):
    mf = root / "SOURCE_MANIFEST.json"
    if mf.is_symlink() or not mf.is_file():
        raise ValueError("Regular frozen source manifest")
    raw = mf.read_bytes()
    if len(raw) > FILE_CAP or raw_pin(raw)["sha256"] != expected:
        raise ValueError("Exact caller-pinned source manifest")
    manifest = json.loads(raw)
    result = {"SOURCE_MANIFEST.json": raw}
    for name, pin in manifest["files"].items():
        path = root / name
        if (Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink()
                or not path.is_file() or path.stat().st_size > FILE_CAP):
            raise ValueError("Bounded regular source member")
        member = path.read_bytes()
        if raw_pin(member) != pin:
            raise ValueError("Source member changed: " + name)
        result[name] = member
    return result


def preserve(output, journal):
    journal.save("ORIGINAL_INDEX.json", {"files": tuple(journal.index), "raw_bytes": journal.bytes})
    members = tuple(sorted(path for path in output.rglob("*") if path.is_file()))
    destination = output.parent / (output.name + ".ORIGINALS.zip")
    if destination.exists():
        raise FileExistsError("No archive replacement")
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in members:
            if path.is_symlink():
                raise ValueError("No archive symlinks")
            archive.write(path, path.relative_to(output).as_posix())
    with destination.open("rb") as stream:
        os.fsync(stream.fileno())
    if destination.stat().st_size > ARCHIVE_CAP:
        raise ValueError("Predeclared archive cap")
    readback = []
    with zipfile.ZipFile(destination, "r") as archive:
        names = tuple(path.relative_to(output).as_posix() for path in members)
        if tuple(archive.namelist()) != names:
            raise ValueError("Exact archive member order and count")
        for name, path in zip(names, members, strict=True):
            raw = archive.read(name)
            if raw != path.read_bytes():
                raise ValueError("Complete ZIP EOF/CRC/member bytes differ")
            readback.append({"name": name, **raw_pin(raw)})
    return {"passed": True, "archive": {"path": str(destination), **raw_pin(destination.read_bytes())},
        "full_members": tuple(readback), "complete_EOF_CRC_and_byte_readback": True}


def main():
    if len(sys.argv) != 4:
        raise ValueError("ROOT EXPECTED_SOURCE_MF OUTPUT_ABSOLUTE")
    root, expected, output = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
    if not output.is_absolute() or output.exists() or not output.parent.is_dir():
        raise ValueError("Existing parent, create-only new absolute output directory")
    if shutil.disk_usage(output.parent).free < 64 << 20:
        raise ValueError("64MiB actual free-disk admission")
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ARCHIVE_CAP, ARCHIVE_CAP))
    started = time.monotonic()
    output.mkdir()
    journal = Journal(output)
    error = None; completed = False; preservation = None
    def alarm(_signum, _frame):
        raise TimeoutError("Frozen wall-clock phase limit")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(40)
    try:
        before = read_sources(root, expected)
        for name, raw in before.items():
            journal.write("frozen_source/" + name, raw)
        journal.save("SOURCE_BEFORE.json", {name: raw_pin(raw) for name, raw in before.items()})
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(root / "source"))
        import qualify_lower
        result = qualify_lower.run(journal)
        if result.get("passed") is not True:
            raise ValueError("Fixed qualification did not pass")
        completed = True
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure), "traceback": traceback.format_exc()}
        journal.save("FAILED_PREFIX.json", {"error": error, "counts": dict(journal.counts), "completed": completed})
    signal.alarm(15)
    try:
        after = read_sources(root, expected)
        journal.save("SOURCE_AFTER.json", {name: raw_pin(raw) for name, raw in after.items()})
        journal.save("PROCESS.json", {"math_completed": completed, "error": error,
            "elapsed_before_archive": time.monotonic()-started, "counts": dict(journal.counts),
            "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "qualification_entered": journal.counts["requests"] > 0,
            "launch_authority_from_external_normal_not_inferred": True})
        preservation = preserve(output, journal)
    except BaseException as failure:
        preservation = {"passed": False, "error": {"type": type(failure).__name__, "message": str(failure)}}
    signal.alarm(0)
    success = completed and error is None and preservation.get("passed") is True
    receipt = {"schema": "ndu.mm4.hard-lower.qualification-receipt.v1", "passed": success,
        "source_manifest_sha256": expected, "output": str(output), "math_error": error,
        "preservation": preservation, "counts": dict(journal.counts), "elapsed": time.monotonic()-started}
    receipt_path = output.parent / (output.name + ".RECEIPT.json")
    raw = json_bytes(receipt)
    with receipt_path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if receipt_path.read_bytes() != raw:
        raise IOError("Complete receipt readback")
    print(json.dumps({"passed": success, "receipt": str(receipt_path), "counts": journal.counts}, sort_keys=True))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
