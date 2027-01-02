"""Physical environment/source guard, then one frozen scientific runner."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback


def retained_text(text, limit, *, tail=False):
    raw = text.encode("utf-8", errors="surrogatepass")
    shown = text[-limit:] if tail else text[:limit]
    return {"text": shown, "utf8_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "retained_utf8_bytes": len(shown.encode("utf-8", errors="surrogatepass")),
            "complete": shown == text, "encoding": "utf-8/surrogatepass",
            "slice": "suffix" if tail else "prefix"}


def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    value = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("bounded regular frozen file")
        raw = bytearray()
        while len(raw) <= cap:
            part = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > cap or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("frozen file changed during read")
        value = bytes(raw)
    except BaseException as error:
        primary = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                primary.source_close_error = error
                message = retained_text(str(error), 2048)
                primary.source_close_error_record = {"type": type(error).__name__,
                    "message": message.pop("text"), "message_retention": message,
                    "errno": getattr(error, "errno", None)}
    if primary is not None:
        raise primary
    return value


def source_identity(root, freeze):
    rows = []
    for item in freeze["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("fixed relative source path")
        raw = read_regular(root / relative, 1024 * 1024)
        row = {"path": item["path"], "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if row != item:
            raise ValueError("frozen full source differs: " + item["path"])
        rows.append(row)
    if len(rows) != len({row["path"] for row in rows}):
        raise ValueError("unique source closure")
    return rows


def main():
    config = json.loads(read_regular(Path(sys.argv[1]), 65536))
    source = Path(config["source_root"])
    if source.resolve() != Path(__file__).resolve().parent:
        raise ValueError("worker must execute from this exact frozen source root")
    freeze_raw = read_regular(source / "SOURCE_FREEZE.json", 65536)
    if hashlib.sha256(freeze_raw).hexdigest() != config["source_freeze_sha256"]:
        raise ValueError("exact source freeze")
    freeze = json.loads(freeze_raw)
    before = source_identity(source, freeze)
    expected = config["expected_environment"]
    if (sys.version.split()[0] != expected["python"] or not expected["python"].startswith("3.12.")
            or expected["torch"] != "2.9.1+cpu" or expected["cuda"] is not None):
        raise ValueError("explicit frozen Python and CPU Torch environment")
    if len(os.sched_getaffinity(0)) != 1 or list(resource.getrlimit(resource.RLIMIT_AS)) != [16 * 1024**3] * 2:
        raise ValueError("one CPU affinity and 16-GiB per-process AS required")
    sys.path.insert(0, str(source))
    from video_io import Evidence, error_record
    evidence = Evidence(config["science_output"])
    report = {"first_error": None, "secondary_errors": [], "completed": False, "phase": "environment"}
    retained = {}
    primary = None
    result_pin = None
    try:
        import torch
        environment = {"python": sys.version, "python_version": sys.version.split()[0],
                       "torch": str(torch.__version__), "cuda": torch.version.cuda,
                       "torch_git": getattr(torch.version, "git_version", None),
                       "default_dtype": str(torch.get_default_dtype()), "torch_origin": torch.__file__,
                       "torch_build": torch.__config__.show(), "affinity": sorted(os.sched_getaffinity(0)),
                       "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
                       "cpu_limit": list(resource.getrlimit(resource.RLIMIT_CPU)),
                       "file_size_limit": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        evidence.document("ENVIRONMENT.json", environment)
        if (str(torch.__version__) != expected["torch"] or torch.version.cuda is not None
                or environment["torch_git"] != "5811a8d7da873dd699ff6687092c225caffcf1bb"
                or torch.get_default_dtype() != torch.float32):
            raise ValueError("observed official Torch identity differs")
        evidence.document("SOURCE_BEFORE.json", before)
        run_fixed_test = importlib.import_module("run_fixed_test")
        run_fixed_test.run(config, evidence, report, retained)
    except BaseException as error:
        primary = error
        report["first_error"] = error_record(error, report.get("phase", "worker"))
        trace = retained_text(traceback.format_exc(), 8192, tail=True)
        report["first_traceback_tail"] = trace.pop("text")
        report["first_traceback_retention"] = trace
        if retained.get("model") is not None and evidence.first is None:
            try:
                report["failure_parameters"] = evidence.tensor("PARAMETERS.FAILURE_PREFIX.pt", retained["model"].state_dict())
            except BaseException as secondary:
                report["secondary_errors"].append(error_record(secondary, "failed_parameter_retention"))
    finally:
        try:
            evidence.close_progress()
        except BaseException as error:
            if primary is None:
                primary = error
                report["first_error"] = error_record(error, "progress_close")
            else:
                report["secondary_errors"].append(error_record(error, "progress_close"))
        try:
            after = source_identity(source, freeze)
            if after != before:
                raise ValueError("science source changed")
            evidence.document("SOURCE_AFTER.json", after, final=True)
        except BaseException as error:
            if primary is None:
                primary = error
                report["first_error"] = error_record(error, "source_after")
            else:
                report["secondary_errors"].append(error_record(error, "source_after"))
        report["meter_final"] = retained["meter"].snapshot() if "meter" in retained else None
        report["evidence_prefix"] = evidence.summary()
        report["status"] = "COMPLETE" if primary is None and report.get("completed") else "FAILED"
        report["completed"] = report["status"] == "COMPLETE"
        try:
            result_pin = evidence.document("RESULT.json", report, final=True)
        except BaseException as error:
            if primary is None:
                primary = error
                report["first_error"] = error_record(error, "RESULT_retention")
            else:
                report["secondary_errors"].append(error_record(error, "RESULT_retention"))
            report["status"] = "FAILED"
            report["completed"] = False
    print(json.dumps({"status": report["status"], "result": result_pin,
                      "first_error": report["first_error"], "secondary_errors": report["secondary_errors"]},
                     sort_keys=True, allow_nan=False), flush=True)
    return 0 if primary is None and report["completed"] and result_pin is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
