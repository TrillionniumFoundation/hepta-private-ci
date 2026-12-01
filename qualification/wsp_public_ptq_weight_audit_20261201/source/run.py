"""One bounded source-native weight audit. DRAFT protocol cannot execute.
No data download, evaluator, model forward, LLM/editor, torch or training import.
The external owner, full request and numeric platform must be reviewed separately.
"""
import time
_WALL_START = time.monotonic()
import argparse
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import stat
import sys
import traceback

SOURCE_NAMES = {
    "source/run.py", "source/ptq_audit.py", "source/author_subset.py",
    "source/input_reader.py", "author/quant.py", "author/eval_llm.py",
    "author/eval_layerwise.py", "author/reference_methods.py",
}
LIMITS = {
    "body_cpu_seconds": 90, "body_wall_seconds": 120,
    "child_rlimit_cpu": [90, 95], "child_rlimit_as_bytes": 2147483648,
    "child_rlimit_fsize_bytes": 67108864, "journal_bytes": 50331648,
    "result_reserve_bytes": 16777216, "minimum_free_bytes": 201326592,
}

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def file_bytes(path, expected, cap=1048576):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or not 0 <= st.st_size <= cap:
        raise ValueError("bounded regular source/protocol")
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError("whole-byte identity: " + path.name)
    return raw

def write_once(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

class Journal:
    """Every returned artifact is serialized and fsynced before acknowledgement.
    A failed write may leave an unconfirmed tail; only the stored prefix is claimed.
    """
    def __init__(self, path):
        self.path = path
        self.stream = path.open("xb")
        self.np = None
        self.count = 0
        self.bytes = 0
        self.digest = hashlib.sha256()
        self.tail_confirmed = True

    def encode(self, value):
        if isinstance(value, bytes):
            return {"type": "original_bytes", **pin(value),
                    "base64": base64.b64encode(value).decode("ascii")}
        if self.np is not None and type(value) is self.np.ndarray:
            raw = value.tobytes(order="C")
            return {"type": "ndarray_original_words", "shape": list(value.shape),
                    "dtype": value.dtype.str, "serialization": "C",
                    **pin(raw), "base64": base64.b64encode(raw).decode("ascii")}
        if self.np is not None and isinstance(value, self.np.generic):
            return self.encode(value.item())
        if isinstance(value, dict):
            if any(type(k) is not str for k in value):
                raise ValueError("string journal keys")
            return {k: self.encode(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.encode(v) for v in value]
        if value is None or type(value) in (bool, str, int, float):
            return value
        raise TypeError("unsupported returned artifact type")

    def save(self, name, value):
        record = json_bytes({"sequence": self.count, "name": name,
                             "returned": self.encode(value)})
        if len(record) > 8388608 or self.bytes + len(record) > LIMITS["journal_bytes"]:
            raise RuntimeError("fixed full-artifact journal byte limit")
        self.tail_confirmed = False
        self.stream.write(record)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.digest.update(record)
        self.bytes += len(record)
        self.count += 1
        self.tail_confirmed = True

    def prefix(self):
        return {"records_fsynced": self.count, "bytes_fsynced": self.bytes,
                "sha256_fsynced_prefix": self.digest.hexdigest(),
                "whole_file_may_have_unconfirmed_tail": not self.tail_confirmed}

    def close(self):
        self.stream.close()

def numeric_record(np):
    extension = Path(np._core._multiarray_umath.__file__)
    exe = Path(sys.executable).resolve()
    return {
        "schema": "hepta.ptq.observed-native-runtime.v1",
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "machine": platform.machine(), "byteorder": sys.byteorder,
        "numpy": np.__version__, "numpy_metadata": importlib.metadata.version("numpy"),
        "numpy_extension": pin(extension.read_bytes()),
        "python_executable": pin(exe.read_bytes()),
        "numpy_cpu_features": dict(np._core._multiarray_umath.__cpu_features__),
        "numpy_error_policy": dict(np.geterr()),
        "environment_threads": {k: os.environ.get(k) for k in
            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "hardware_RN_gradual_certified": False,
        "author_numeric_profile_reproduced": False,
        "scope": "Recorded source-native arithmetic; independent exact post-audit of the returned F32 words.",
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    protocol_path = Path(args.protocol)
    raw_protocol = protocol_path.read_bytes()
    if len(raw_protocol) > 1048576 or hashlib.sha256(raw_protocol).hexdigest() != args.protocol_sha256:
        raise ValueError("exact protocol")
    p = json.loads(raw_protocol)
    if p["status"] != "FROZEN_FOR_ONE_PUBLIC_WEIGHT_ONLY_AUDIT":
        raise ValueError("DRAFT is not executable")
    if p["limits"] != LIMITS or set(p["source_files"]) != SOURCE_NAMES:
        raise ValueError("fixed source and budget scope")
    if (tuple(resource.getrlimit(resource.RLIMIT_CPU)) != (90, 95)
            or resource.getrlimit(resource.RLIMIT_AS) != (2147483648, 2147483648)
            or resource.getrlimit(resource.RLIMIT_FSIZE) != (67108864, 67108864)):
        raise ValueError("external owner must set the declared child limits")
    if not sys.dont_write_bytecode:
        raise ValueError("entry requires Python -B")
    out = Path(args.output)
    if out.exists():
        raise FileExistsError("create-only output")
    if shutil.disk_usage(out.parent).free < LIMITS["minimum_free_bytes"]:
        raise RuntimeError("fixed free-space gate")
    out.mkdir(mode=0o700)
    fd = os.open(out.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    journal = Journal(out / "RETURNED_ARTIFACTS.jsonl")
    progress = {}
    report = {"schema": "hepta.ptq.weight-only-result.v1", "status": "FAILED",
              "protocol": pin(raw_protocol), "progress": progress,
              "model_forwards": 0, "dataset_reads": 0, "new_writer_calls": 0,
              "training": 0, "source_execution_authorized_by_protocol": True}
    root = Path(__file__).resolve().parent.parent
    before = None
    np = None
    authenticated = {}
    error = None
    try:
        def budget():
            if time.process_time() > LIMITS["body_cpu_seconds"] or time.monotonic() - _WALL_START > LIMITS["body_wall_seconds"]:
                raise TimeoutError("body budget")
        budget()
        authenticated = {n: file_bytes(root/n, q) for n, q in p["source_files"].items()}
        journal.save("SOURCE_ORIGINAL_BYTES", authenticated)
        journal.save("PROTOCOL_ORIGINAL_BYTES", raw_protocol)
        if (platform.python_implementation() != "CPython"
                or not (3, 11) <= sys.version_info[:2] < (3, 15)
                or sys.platform != "linux" or platform.machine() != "x86_64"
                or sys.byteorder != "little"):
            raise ValueError("predeclared platform/API range")
        version = importlib.metadata.version("numpy")
        if version.split(".")[0] != "2":
            raise ValueError("predeclared NumPy 2.x API range")
        import numpy as np
        journal.np = np
        before = numeric_record(np)
        journal.save("NUMERIC_BEFORE", before)
        if before["numpy"] != version:
            raise ValueError("installed/imported NumPy version")
        if any(v != "1" for v in before["environment_threads"].values()) or len(before["cpu_affinity"]) != 1:
            raise ValueError("one CPU and four single-thread pool variables")
        budget()
        # Source root was authenticated before these fixed local imports.
        if any(n in sys.modules for n in ("input_reader", "author_subset", "ptq_audit")):
            raise ValueError("unexpected preloaded task module")
        import input_reader
        import author_subset
        import ptq_audit
        for module in (input_reader, author_subset, ptq_audit):
            if Path(module.__file__).resolve() != root/"source"/(module.__name__ + ".py"):
                raise ValueError("authenticated task module origin")
        if p["original_inputs"] != {n: {"bytes": x[0], "sha256": x[1]}
                                   for n, x in input_reader.PINS.items()}:
            raise ValueError("fixed three public original inputs")
        fl, q0, text = input_reader.load_three(np, Path(args.inputs), budget, journal.save)
        author, pins = author_subset.load(np, root/"author")
        journal.save("AUTHOR_FUNCTION_SOURCE_AUTHENTICATION", pins)
        result = ptq_audit.audit(np, fl, q0, text, author, budget, journal.save, progress)
        journal.save("AUDIT_RETURNED", result)
        report["audit"] = result
        budget()
        report["status"] = "COMPLETE"
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc),
                 "traceback": traceback.format_exc(limit=12)}
        report["error"] = error
        report["status"] = "FAILED"
    finally:
        try:
            if before is not None:
                after = numeric_record(np)
                journal.save("NUMERIC_AFTER", after)
                report["numeric_record_unchanged"] = after == before
                if after != before:
                    raise ValueError("observed runtime changed")
            if authenticated:
                now = {n: file_bytes(root/n, q) for n, q in p["source_files"].items()}
                report["source_bytes_unchanged"] = now == authenticated
                if now != authenticated:
                    raise ValueError("source bytes changed")
            if time.process_time() > LIMITS["body_cpu_seconds"] or time.monotonic() - _WALL_START > LIMITS["body_wall_seconds"]:
                raise TimeoutError("final body budget")
        except BaseException as exc:
            report["status"] = "FAILED"
            report["finalization_error"] = {"type": type(exc).__name__, "message": str(exc)}
        report["journal"] = journal.prefix()
        report["self_process_cpu_seconds_before_result_write"] = time.process_time()
        report["self_wall_seconds_before_result_write"] = time.monotonic() - _WALL_START
        report["cost_scope"] = "Process CPU includes interpreter entry; self wall starts at first time import. Final result write/exit and external owner/archive costs require independent wait4."
        report["external_terminal_verified_here"] = False
        report["author_accuracy_reproduced"] = False
        report["Hepta_NDU_quality_or_adoption_authority"] = False
        journal.close()
        final = json_bytes(report)
        if len(final) > 2097152:
            raise RuntimeError("bounded failure/result receipt")
        write_once(out/"RESULT.json", final)
    print(json.dumps({"status": report["status"], "result": pin(final)}, sort_keys=True), flush=True)
    return 0 if report["status"] == "COMPLETE" else 1

if __name__ == "__main__":
    raise SystemExit(main())
