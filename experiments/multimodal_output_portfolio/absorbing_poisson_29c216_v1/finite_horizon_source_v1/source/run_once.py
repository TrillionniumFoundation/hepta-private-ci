#!/usr/bin/env python3
"""One single-process bounded run; root alone may execute this frozen source."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
import zlib


VERSION = "ndu.modal4.absorbing-poisson.finite-horizon.once.v1"
MIB = 1 << 20
LIMITS = {"cpu_soft_seconds": 440, "cpu_hard_seconds": 470,
          "address_space_bytes": 512 * MIB, "single_cpu": True,
          "math_wall_seconds": 480, "finalization_wall_seconds": 60,
          "absolute_wall_seconds": 540, "journal_bytes": 72 * MIB,
          "single_record_bytes": 4 * MIB, "record_count": 16000,
          "named_request_count": 6048, "raw_total_bytes": 96 * MIB,
          "zip_bytes": 97 * MIB, "receipt_bytes": MIB, "artifact_total_bytes": 98 * MIB,
          "export_total_bytes": 200 * MIB, "minimum_free_disk_bytes": 384 * MIB}
STATE = {"finalizing": False}


class BudgetExceeded(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def sync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def file_pin(path):
    h, size = hashlib.sha256(), 0
    with path.open("rb") as f:
        for data in iter(lambda: f.read(MIB), b""):
            h.update(data)
            size += len(data)
    return {"bytes": size, "sha256": h.hexdigest()}


def error_info(error):
    return {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}


def source_read(package, expected_manifest):
    path = package / "SOURCE_MANIFEST.json"
    raw = path.read_bytes()
    if len(raw) > MIB or sha(raw) != expected_manifest:
        raise ValueError("Frozen manifest identity differs")
    manifest = json.loads(raw)
    members = manifest["members"]
    if type(members) is not list or not 1 <= len(members) <= 48:
        raise ValueError("Complete bounded source manifest required")
    seen, rows, originals = set(), [], []
    for member in members:
        name = member["name"]
        rel = Path(name)
        if (type(name) is not str or rel.is_absolute() or ".." in rel.parts
                or name in seen or rel.as_posix() != name):
            raise ValueError("Source member name")
        seen.add(name)
        p = package / rel
        if p.is_symlink() or not stat.S_ISREG(p.lstat().st_mode):
            raise ValueError("Regular non-symlink source required")
        data = p.read_bytes()
        cap = 2 * MIB if name == "inputs/B2_RESULT.original.json" else MIB
        if len(data) > cap or len(data) != member["bytes"] or sha(data) != member["sha256"]:
            raise ValueError("Complete source member identity differs: " + name)
        rows.append({"name": name, "bytes": len(data), "sha256": sha(data)})
        originals.append((name, data))
    return {"manifest": {"bytes": len(raw), "sha256": sha(raw)}, "members": rows}, originals, raw


class Store:
    def __init__(self, root):
        self.root, self.bytes = root, 0

    def charge(self, n, reserve=0):
        if self.bytes + n > LIMITS["raw_total_bytes"] - reserve:
            raise BudgetExceeded("Complete raw output hard cap")
        self.bytes += n

    def create(self, name, data, cap=2 * MIB):
        if len(data) > cap:
            raise BudgetExceeded("Complete control/file cap")
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Output member path")
        path = self.root / rel
        missing = []
        current = path.parent
        while current != self.root and not current.exists():
            missing.append(current)
            current = current.parent
        if current != self.root and self.root not in current.parents:
            raise ValueError("Owned output namespace only")
        for parent in (current, *current.parents):
            if parent == self.root or self.root in parent.parents:
                if parent.is_symlink() or not parent.is_dir():
                    raise ValueError("No output namespace symlink")
        for directory in reversed(missing):
            directory.mkdir(mode=0o700, exist_ok=False)
            sync_dir(directory.parent)
        self.charge(len(data))
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if path.read_bytes() != data:
            raise IOError("Create-only complete byte readback")
        sync_dir(path.parent)
        return {"name": name, "bytes": len(data), "sha256": sha(data)}


class Trace:
    def __init__(self, store, strict, started):
        self.store, self.strict, self.started = store, strict, started
        self.path = store.root / "TRACE.jsonl"
        self.stream = self.path.open("xb+")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        sync_dir(store.root)
        self.index, self.calls = [], []
        self.bytes, self.checks = 0, 0
        self.case, self.closed, self.last_return = "SETUP", False, None

    def before(self):
        if self.closed:
            raise ValueError("Trace is closed")
        if not STATE["finalizing"] and time.monotonic() - self.started >= LIMITS["math_wall_seconds"]:
            raise BudgetExceeded("Fixed mathematical wall limit")

    def save(self, event, role, value, call_id=None, emergency=False):
        if self.closed:
            raise ValueError("Trace is closed")
        if not emergency:
            self.before()
        data = encoded({"sequence": len(self.index) + 1, "case": self.case,
                        "event": event, "role": role, "call_id": call_id,
                        "value": self.strict.project(value)})
        reserve = 0 if emergency else 65536
        if (len(data) > LIMITS["single_record_bytes"]
                or len(self.index) >= LIMITS["record_count"] - (0 if emergency else 8)
                or self.bytes + len(data) > LIMITS["journal_bytes"] - reserve):
            raise BudgetExceeded("Full record/journal hard cap; no truncated success")
        offset = self.bytes
        self.store.charge(len(data), reserve)
        self.stream.seek(offset)
        self.stream.write(data)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.seek(offset)
        if self.stream.read(len(data)) != data:
            raise IOError("Journal fsync complete byte readback")
        pin = {"sequence": len(self.index) + 1, "offset": offset, "bytes": len(data),
               "sha256": sha(data), "event": event, "role": role, "case": self.case}
        self.index.append(pin)
        self.bytes += len(data)
        return pin

    def has_float(self, value):
        if type(value) is float:
            return True
        if type(value) in (tuple, list):
            return any(self.has_float(x) for x in value)
        if type(value) is dict:
            return any(self.has_float(x) for x in value.values())
        return False

    def call(self, role, function, request, expected=None):
        if len(self.calls) >= LIMITS["named_request_count"]:
            raise BudgetExceeded("Predeclared named boundary count")
        call = {"id": len(self.calls) + 1, "role": role, "case": self.case,
                "attempted": False, "returned": False, "retained": False,
                "expected_exception": None if expected is None else expected.__name__}
        self.calls.append(call)
        try:
            call["request"] = self.save("request", role, request, call["id"])
            self.before()
            call["attempted"] = True
            value = function()
            call["returned"] = True
            call["return"] = self.save("return", role, value, call["id"])
            call["retained"] = True
            self.last_return = call["return"]
            if role == "risk":
                call["risk_branch"] = value["branch"]
            # Finite float hex values and nonfinite NaN/Inf semantics are saved
            # BEFORE exact-domain rejection.  This is not a NaN-payload claim.
            if self.has_float(value):
                raise TypeError("Unexpected floating return retained; exact mathematical domain rejects")
            if expected is not None:
                raise AssertionError("Expected rejection did not occur; complete return retained")
            return value
        except BaseException as error:
            info = dict(error_info(error), operator_returned_before_error=call["returned"])
            call["exception"] = info
            try:
                call["failure"] = self.save("exception", role, info, call["id"], emergency=True)
            except BaseException as retain_error:
                call["failure_retention_error"] = error_info(retain_error)
                raise error
            if expected is not None and type(error) is expected and not call["returned"]:
                call["expected_exception_retained"] = True
                return {"expected_exception": info, "call_id": call["id"], "failure_return": call["failure"]}
            raise

    def check(self, name, truth, evidence):
        self.checks += 1
        self.save("check", name, {"passed": bool(truth), "evidence": evidence})
        if not truth:
            raise AssertionError(name)

    def control(self, name, value):
        return self.store.create(name, encoded(self.strict.project(value)), 8 * MIB)

    def saved_value(self, pin):
        if pin not in self.index:
            raise ValueError("Unknown acknowledged record")
        self.stream.seek(pin["offset"])
        data = self.stream.read(pin["bytes"])
        if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
            raise IOError("Saved original record changed")
        return self.strict.unproject(json.loads(data)["value"])

    def counts(self):
        roles = {}
        for c in self.calls:
            r = roles.setdefault(c["role"], {"requested": 0, "attempted": 0, "returned": 0,
                                             "retained": 0, "expected_exceptions": 0})
            r["requested"] += 1
            for name in ("attempted", "returned", "retained"):
                r[name] += int(c[name])
            r["expected_exceptions"] += int(c.get("expected_exception_retained", False))
        return {"requested": len(self.calls), "attempted": sum(c["attempted"] for c in self.calls),
                "returned": sum(c["returned"] for c in self.calls), "retained": sum(c["retained"] for c in self.calls),
                "expected_exceptions": sum(c.get("expected_exception_retained", False) for c in self.calls),
                "roles": roles, "checks": self.checks, "records": len(self.index), "journal_bytes": self.bytes}

    def close_and_read(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        self.closed = True
        offset = 0
        with self.path.open("rb") as f:
            for pin in self.index:
                data = f.read(pin["bytes"])
                if pin["offset"] != offset or len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
                    raise IOError("Complete saved journal identity differs")
                value = json.loads(data)
                restored = self.strict.unproject(value["value"])
                if encoded(dict(value, value=self.strict.project(restored))) != data:
                    raise ValueError("Full typed saved-return roundtrip differs")
                offset += len(data)
            if f.read(1):
                raise ValueError("Unacknowledged journal suffix; no success promotion")
        return {"records": len(self.index), "bytes": offset, "file": file_pin(self.path),
                "full_typed_sha_eof": True, "no_scientific_replay": True}


def limit_resource(kind, soft, hard):
    old_hard = resource.getrlimit(kind)[1]
    if old_hard != resource.RLIM_INFINITY and hard > old_hard:
        raise ValueError("Inherited hard resource limit cannot be raised")
    resource.setrlimit(kind, (soft, hard))


def interrupt(signum, _frame):
    if STATE["finalizing"]:
        os._exit(124 if signum == signal.SIGALRM else 137)
    if signum == signal.SIGXCPU:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    else:
        signal.alarm(LIMITS["finalization_wall_seconds"])
    raise BudgetExceeded("Fixed CPU/wall limit; preserve prefix without retry")


def inventory(root):
    rows, total = [], 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        if len(Path(directory).relative_to(root).parts) > 6:
            raise ValueError("Bounded output nesting")
        if any((Path(directory) / d).is_symlink() for d in dirs):
            raise ValueError("No output directory symlinks")
        for name in sorted(files):
            p = Path(directory) / name
            s = p.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError("Single-link regular original output required")
            row = {"name": p.relative_to(root).as_posix(), **file_pin(p)}
            total += row["bytes"]
            rows.append(row)
            if total > LIMITS["raw_total_bytes"] or len(rows) > 128:
                raise BudgetExceeded("Raw/member hard output cap")
    return {"members": sorted(rows, key=lambda r: r["name"]), "bytes": total}


class CappedWriter:
    def __init__(self, file):
        self.file = file

    def write(self, data):
        if self.file.tell() + len(data) > LIMITS["zip_bytes"]:
            raise BudgetExceeded("Complete ZIP hard byte cap")
        return self.file.write(data)

    def __getattr__(self, name):
        return getattr(self.file, name)


def archive_all(store, artifact):
    before = inventory(store.root)
    store.create("FILE_MANIFEST.json", encoded(before), MIB)
    complete = inventory(store.root)
    expected = {row["name"]: row for row in complete["members"]}
    with artifact.open("xb+") as f:
        with zipfile.ZipFile(CappedWriter(f), "w", compression=zipfile.ZIP_STORED) as z:
            for row in complete["members"]:
                info = zipfile.ZipInfo(row["name"], date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.external_attr = 0o100600 << 16
                with (store.root / row["name"]).open("rb") as src, z.open(info, "w") as dst:
                    for b in iter(lambda: src.read(MIB), b""):
                        dst.write(b)
        f.flush()
        os.fsync(f.fileno())
    sync_dir(artifact.parent)
    verified = []
    with zipfile.ZipFile(artifact, "r") as z:
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError("Archive member set changed")
        for name in names:
            h, n, crc = hashlib.sha256(), 0, 0
            with z.open(name) as f:
                for b in iter(lambda: f.read(MIB), b""):
                    h.update(b); n += len(b); crc = zlib.crc32(b, crc)
                if f.read(1):
                    raise ValueError("Archive trailing bytes")
            if (n != expected[name]["bytes"] or h.hexdigest() != expected[name]["sha256"]
                    or (crc & 0xffffffff) != z.getinfo(name).CRC):
                raise ValueError("Full member SHA/CRC differs")
            verified.append({"name": name, "bytes": n, "sha256": h.hexdigest(), "crc32": crc & 0xffffffff})
    if inventory(store.root) != complete:
        raise ValueError("Original files changed during archive")
    return {"archive": {"name": artifact.name, **file_pin(artifact)}, "raw_bytes": complete["bytes"],
            "members": verified, "full_sha_crc_eof": True, "compression": "ZIP_STORED"}


def run(output, expected_manifest):
    started = time.monotonic()
    package = Path(__file__).resolve().parent.parent
    before, source_bytes, manifest_bytes = source_read(package, expected_manifest)
    root = output.resolve()
    artifact = root.parent / (root.name + ".original.zip")
    receipt_path = root.parent / (root.name + ".RECEIPT.json")
    if root.exists() or artifact.exists() or receipt_path.exists():
        raise ValueError("Create-only run paths; existing attempt may not be resumed or overwritten")
    root.mkdir(exist_ok=False)
    sync_dir(root.parent)
    store = Store(root)
    trace = None
    body_returned, body_pin, failure, readback, archive = False, None, None, None, None
    errors, after, result = [], None, None
    store.create("REQUEST.json", encoded({"schema": VERSION, "argv": sys.argv, "output": str(root),
                    "artifact": str(artifact), "source_manifest_sha256": expected_manifest,
                    "single_process": True, "auto_retry": False, "limits": LIMITS}), MIB)
    store.create("SOURCE_BEFORE.json", encoded(before), MIB)
    store.create("SOURCE_MANIFEST.original.json", manifest_bytes, MIB)
    for name, data in source_bytes:
        store.create("source_originals/" + name, data, 2 * MIB if name == "inputs/B2_RESULT.original.json" else MIB)
    signal.signal(signal.SIGALRM, interrupt)
    signal.signal(signal.SIGXCPU, interrupt)
    signal.alarm(max(1, math.ceil(LIMITS["math_wall_seconds"] - (time.monotonic() - started))))
    try:
        if sys.version_info < (3, 10):
            raise ValueError("Python >=3.10 standard-library profile")
        fs = os.statvfs(root)
        free = fs.f_bavail * fs.f_frsize
        if free < LIMITS["minimum_free_disk_bytes"]:
            raise BudgetExceeded("At least 384 MiB of available output disk required")
        affinity = sorted(os.sched_getaffinity(0))
        if not affinity:
            raise ValueError("No admitted CPU")
        os.sched_setaffinity(0, {affinity[0]})
        limit_resource(resource.RLIMIT_CPU, LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"])
        limit_resource(resource.RLIMIT_AS, LIMITS["address_space_bytes"], LIMITS["address_space_bytes"])
        limit_resource(resource.RLIMIT_FSIZE, LIMITS["zip_bytes"], LIMITS["zip_bytes"])
        sys.dont_write_bytecode = True
        if hasattr(sys, "set_int_max_str_digits"):
            sys.set_int_max_str_digits(12000)
        sys.path.insert(0, str(package / "source"))
        sys.path.insert(0, str(package / "source" / "vendor"))
        from vendor import kl_portfolio_once as strict
        from fh_experiment import evaluate
        import jump_input
        store.create("ENVIRONMENT.json", encoded({"python": sys.version, "raw_executable": sys.executable,
            "resolved_executable": str(Path(sys.executable).resolve()), "executable": file_pin(Path(sys.executable).resolve()),
            "pid": os.getpid(), "parent_pid": os.getppid(), "affinity_before": affinity,
            "actual_runtime_parent_job": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "affinity": sorted(os.sched_getaffinity(0)), "available_disk_bytes": free,
            "source_manifest_sha256": expected_manifest, "stdlib_only": True,
            "host_is_actual_runtime_not_predeclared_cloud": True}), MIB)
        trace = Trace(store, strict, started)
        trace.save("request", "whole_fixed_development_analysis", {"fixed_source": before, "limits": LIMITS,
            "same_two_exposed_development_rows": ("P18_08", "P31_06"),
            "new_target_model_native_codec_calls": 0})
        input_path = package / "inputs" / "B2_RESULT.original.json"
        raw = input_path.read_bytes()
        input_pin = store.create("INPUT_B2_RESULT.original.json", raw, 2 * MIB)
        if input_pin["bytes"] != jump_input.RESULT_BYTES or input_pin["sha256"] != jump_input.RESULT_SHA:
            raise ValueError("Fixed complete saved input; actual bytes retained before rejection")
        body = evaluate(raw, trace)
        body_returned = True
        body_pin = trace.control("FULL_RETURN.json", body)
    except BaseException as error:
        failure = error_info(error)
        if trace is not None and not trace.closed:
            try:
                trace.save("failure", "whole_fixed_development_analysis", failure, emergency=True)
            except BaseException as e:
                errors.append({"stage": "failure_retention", **error_info(e)})
    finally:
        STATE["finalizing"] = True
        remaining = LIMITS["absolute_wall_seconds"] - (time.monotonic() - started)
        signal.alarm(max(1, min(LIMITS["finalization_wall_seconds"], math.ceil(remaining))))
        if trace is not None:
            try:
                readback = trace.close_and_read()
            except BaseException as error:
                errors.append({"stage": "complete_typed_readback", **error_info(error)})
            for name, value in (("CALLS.json", trace.calls), ("RECORD_INDEX.json", trace.index), ("READBACK.json", readback)):
                try:
                    trace.control(name, value)
                except BaseException as error:
                    errors.append({"stage": name, **error_info(error)})
        try:
            after, _, _ = source_read(package, expected_manifest)
            if after != before:
                raise ValueError("Sources changed")
            store.create("SOURCE_AFTER.json", encoded(after), MIB)
        except BaseException as error:
            errors.append({"stage": "source_after", **error_info(error)})
        counts = trace.counts() if trace is not None else None
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result = {"schema": VERSION, "body_returned": body_returned, "full_return": body_pin,
                  "passed_before_archive": body_returned and body_pin is not None and failure is None and not errors,
                  "failure": failure, "finalization_errors": errors, "counts": counts,
                  "readback": readback, "source_before": before, "source_after": after,
                  "usage": {"wall_seconds_before_archive_hex": (time.monotonic() - started).hex(),
                            "user_cpu_seconds_hex": usage.ru_utime.hex(), "system_cpu_seconds_hex": usage.ru_stime.hex(),
                            "max_rss_kib_linux": usage.ru_maxrss},
                  "final_pass_requires_sibling_receipt_and_normal_exit_zero": True,
                  "old_profiles_models_targets_unchanged": True,
                  "original_native_model_codec_or_new_target_calls": 0,
                  "new_model": "one-live-node absorbing Poisson finite-horizon recursive utility",
                  "finite_horizon_interval_Euler_body_completed": body_returned,
                  "generator_or_clock_deployment": False}
        try:
            store.create("RESULT.json", encoded(result), 3 * MIB)
            archive = archive_all(store, artifact)
        except BaseException as error:
            errors.append({"stage": "archive_or_result", **error_info(error)})
        passed = bool(result["passed_before_archive"] and not errors and archive and archive["full_sha_crc_eof"])
        receipt = {"schema": VERSION, "passed": passed, "normal_must_succeed": True,
                   "failure": failure, "finalization_errors": errors, "source_manifest_sha256": expected_manifest,
                   "counts": counts, "archive": archive, "source_before": before, "source_after": after,
                   "single_process_cpu_hard_seconds": LIMITS["cpu_hard_seconds"],
                   "wall_seconds_hex": (time.monotonic() - started).hex(),
                   "no_auto_retry": True}
        try:
            data = encoded(receipt)
            if len(data) > LIMITS["receipt_bytes"]:
                raise BudgetExceeded("Final full receipt cap")
            actual_raw = inventory(root)["bytes"]
            actual_zip = artifact.stat().st_size if artifact.exists() else 0
            if actual_zip + len(data) > LIMITS["artifact_total_bytes"]:
                raise BudgetExceeded("Complete ZIP plus receipt exceeds 98 MiB artifact cap")
            if actual_raw + actual_zip + len(data) + 3 * MIB > LIMITS["export_total_bytes"]:
                raise BudgetExceeded("Whole output cap including reserved normal streams")
            with receipt_path.open("xb") as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            if receipt_path.read_bytes() != data:
                raise IOError("Final receipt readback")
            sync_dir(receipt_path.parent)
        except BaseException as error:
            passed = False
            receipt["passed"] = False
            receipt["finalization_errors"].append({"stage": "final_receipt", **error_info(error)})
        signal.alarm(0)
    print(json.dumps({"schema": VERSION, "passed": passed, "counts": counts,
                      "receipt": {"path": str(receipt_path), **file_pin(receipt_path)} if receipt_path.exists() else None,
                      "archive": None if archive is None else archive["archive"],
                      "failure": failure, "finalization_errors": errors}, sort_keys=True, allow_nan=False), flush=True)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-manifest-sha", required=True)
    args = parser.parse_args()
    if len(args.expected_manifest_sha) != 64 or any(c not in "0123456789abcdef" for c in args.expected_manifest_sha):
        raise ValueError("Explicit frozen manifest SHA256 is required")
    return run(args.output, args.expected_manifest_sha)


if __name__ == "__main__":
    raise SystemExit(main())
