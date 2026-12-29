"""Single frozen validation entry. Importing this module builds no model."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import time

PREFIX = "tools/hcsn/ndu_same_forward_20261228/"
INTERNAL_SECONDS = 150
MAX_REPORT_BYTES = 2_097_152
MAX_SOURCE_FILE_BYTES = 100_000
MAX_SOURCE_READ_BYTES = 600_000
MAX_CHECKS = 256
MAX_REJECTIONS = 64


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def error_record(error, phase):
    return {"phase": phase, "type": type(error).__name__, "message": str(error)[:1024]}


def metadata(value):
    return {name: str(getattr(value, "st_" + name))
            for name in ("dev", "ino", "mode", "size", "mtime_ns", "ctime_ns")}


def read_source(path, cap, work):
    row = {"path": str(path), "bytes_read": 0, "error": None, "closed": False}
    work["reads"].append(row)
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(fd)
        row["before"] = metadata(before)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("source_file_bounds")
        chunks = []
        while True:
            piece = os.read(fd, min(65536, cap + 1 - row["bytes_read"]))
            row["bytes_read"] += len(piece)
            work["bytes_read"] += len(piece)
            if row["bytes_read"] > cap or work["bytes_read"] > MAX_SOURCE_READ_BYTES:
                raise ValueError("source_read_cap")
            if not piece:
                break
            chunks.append(piece)
        after = os.fstat(fd)
        row["after"] = metadata(after)
        data = b"".join(chunks)
        if row["before"] != row["after"] or len(data) != before.st_size:
            raise ValueError("source_changed_while_reading")
        row["sha256"] = hashlib.sha256(data).hexdigest()
        return data, row
    except BaseException as error:
        row["error"] = error_record(error, "source_read")
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as cleanup:
                row["cleanup_error"] = error_record(cleanup, "source_close")
                if row["error"] is None:
                    row["error"] = row["cleanup_error"]
                    raise


def verify_sources(repo, freeze, work):
    rows = freeze["files"]
    if (freeze["schema"] != "hepta.hcsn.same-forward-source-freeze.v1"
            or len(rows) != 12 or len({r["path"] for r in rows}) != 12):
        raise ValueError("source_freeze_schema")
    result = []
    for row in rows:
        rel = Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("source_path")
        path = repo / rel
        data, observed = read_source(path, MAX_SOURCE_FILE_BYTES, work)
        if len(data) != row["bytes"] or observed["sha256"] != row["sha256"]:
            raise ValueError("source_pin_mismatch:" + row["path"])
        result.append({"path": row["path"], "bytes": len(data),
                       "sha256": observed["sha256"], "metadata": observed["after"]})
    return result


class Recorder:
    def __init__(self, result, deadline):
        self.result, self.deadline = result, deadline
        self.torch = None

    def guard(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("validation_internal_deadline")

    def check(self, label, condition, detail=None):
        self.guard()
        if len(self.result["checks"]) >= MAX_CHECKS:
            raise RuntimeError("check_cap")
        row = {"case": self.result["current_case"], "label": label,
               "pass": bool(condition), "detail": detail}
        self.result["checks"].append(row)
        if not row["pass"]:
            raise AssertionError(label)

    def close(self, label, actual, expected):
        self.check(label + ":present", actual is not None)
        self.check(label + ":shape_dtype", actual.shape == expected.shape
                   and actual.dtype == expected.dtype and actual.device == expected.device)
        delta = float((actual.detach() - expected.detach()).abs().max())
        self.check(label, self.torch.allclose(actual, expected, rtol=3e-7, atol=3e-11),
                   {"max_abs_difference_hex": delta.hex(),
                    "rtol": "3e-7", "atol": "3e-11"})

    def reject(self, label, callback, expected):
        self.guard()
        if len(self.result["rejections"]) >= MAX_REJECTIONS:
            raise RuntimeError("rejection_cap")
        observation = None
        try:
            callback()
        except Exception as error:
            observation = error_record(error, "declared_rejection")
        self.result["rejections"].append(
            {"case": self.result["current_case"], "label": label,
             "expected_message": expected, "observed": observation})
        self.check(label + ":rejected",
                   observation is not None and observation["message"] == expected)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    started = time.monotonic_ns()
    result = {"schema": "hepta.hcsn.same-forward-validation.v1",
              "complete": False, "first_error": None, "cleanup_errors": [],
              "current_case": None, "cases": [], "checks": [], "rejections": [],
              "source_work": {"reads": [], "bytes_read": 0},
              "model_work": None, "environment": None,
              "entry_attempts": 1, "scientific_replays": 0,
              "native_interval_or_account_claim": False}
    recorder = Recorder(result, time.monotonic() + INTERNAL_SECONDS)
    ledger, freeze, repo, output_fd = None, None, None, None
    try:
        repo = Path(args.repo_root).resolve(strict=True)
        output = Path(args.output).resolve()
        if repo == output or repo in output.parents:
            raise ValueError("report_must_be_outside_source_tree")
        output_fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        if Path(__file__).resolve() != repo / (PREFIX + "validate.py"):
            raise ValueError("entry_source_location")
        freeze_bytes, freeze_observed = read_source(
            Path(args.freeze).resolve(strict=True), 65536, result["source_work"])
        if freeze_observed["sha256"] != args.freeze_sha256:
            raise ValueError("external_freeze_pin_mismatch")
        freeze = json.loads(freeze_bytes)
        result["freeze"] = {"bytes": len(freeze_bytes),
                            "sha256": freeze_observed["sha256"]}
        result["source_before"] = verify_sources(repo, freeze, result["source_work"])
        recorder.guard()
        # Imports are after the frozen source checks and inside the failure journal.
        import numpy as np
        import torch
        result["environment"] = {"python": sys.version, "numpy": np.__version__,
                                 "torch": torch.__version__, "device": "cpu",
                                 "dtype": "torch.float64"}
        if np.__version__ != "2.3.5" or torch.__version__ != "2.9.1+cpu":
            raise ValueError("frozen_cpu_environment_version")
        torch.set_num_threads(2)
        result["environment"]["torch_threads"] = torch.get_num_threads()
        from .cases import CASES
        from .fixtures import EXPECTED, Ledger
        from .evidence import observe_case_model_work
        for row in freeze["files"]:
            if row["path"].endswith("__init__.py"):
                continue
            name = row["path"][:-3].replace("/", ".")
            module = sys.modules[__name__] if name.endswith(".validate") else importlib.import_module(name)
            if Path(module.__file__).resolve() != repo / row["path"]:
                raise ValueError("imported_source_location:" + name)
        ledger = Ledger()
        recorder.torch = torch
        for label, case in CASES:
            recorder.guard()
            result["current_case"] = label
            row = {"label": label, "complete": False,
                   "checks_start": len(result["checks"]), "first_error": None}
            result["cases"].append(row)
            print(json.dumps({"phase": "case_started", "label": label}), flush=True)
            try:
                case(recorder, ledger)
                row["complete"] = True
            except BaseException as error:
                row["first_error"] = error_record(error, label)
                raise
            finally:
                row["checks_end"] = len(result["checks"])
                observe_case_model_work(result, row, ledger.summary)
            print(json.dumps({"phase": "case_completed", "label": label,
                              "counts": result["model_work"]["counts"]}), flush=True)
        recorder.check("exact_predeclared_model_counts",
                       result["model_work"]["counts"] == EXPECTED)
        result["current_case"] = None
        result["complete"] = True
    except BaseException as error:
        result["first_error"] = error_record(error, result["current_case"] or "entry")
        result["complete"] = False
    finally:
        if ledger is not None:
            try:
                result["model_work"] = ledger.summary()
            except BaseException as error:
                result["cleanup_errors"].append(error_record(error, "final_model_observation"))
                if result["first_error"] is None:
                    result["first_error"] = result["cleanup_errors"][-1]
                result["complete"] = False
        if freeze is not None and "source_before" in result:
            try:
                result["source_after"] = verify_sources(repo, freeze, result["source_work"])
                if result["source_before"] != result["source_after"]:
                    raise RuntimeError("source_identity_changed_during_entry")
            except BaseException as error:
                result["cleanup_errors"].append(error_record(error, "source_after"))
                if result["first_error"] is None:
                    result["first_error"] = result["cleanup_errors"][-1]
                result["complete"] = False
        result["elapsed_ns"] = str(time.monotonic_ns() - started)
        try:
            data = encoded(result)
            if len(data) > MAX_REPORT_BYTES:
                raise RuntimeError("report_byte_cap")
            if output_fd is None:
                raise RuntimeError("report_file_unavailable")
            view = memoryview(data)
            while view:
                count = os.write(output_fd, view)
                if count <= 0:
                    raise OSError("short_report_write")
                view = view[count:]
            os.fsync(output_fd)
            closing_fd, output_fd = output_fd, None
            os.close(closing_fd)
            print(json.dumps({"phase": "entry_finished", "complete": result["complete"],
                              "first_error": result["first_error"], "bytes": len(data),
                              "sha256": hashlib.sha256(data).hexdigest()}), flush=True)
        except BaseException as error:
            print(json.dumps({"phase": "report_failure", "error": error_record(error, "report"),
                              "complete": False, "preserved_prefix": result}), flush=True)
            result["complete"] = False
        finally:
            if output_fd is not None:
                closing_fd, output_fd = output_fd, None
                try:
                    os.close(closing_fd)
                except BaseException as cleanup:
                    print(json.dumps({"phase": "report_close_failure",
                                      "error": error_record(cleanup, "report_close"),
                                      "complete": False}), flush=True)
                    result["complete"] = False
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
