"""One fixed pure-return qualification; no model or numerical library is loaded."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from checked_io import report_error, write_json
from outer_support import checked_manifest, record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    error, passed, finalization_errors = None, False, []
    try:
        here = Path(__file__).resolve().parent
        checked_manifest(here, "SOURCE_MANIFEST.json", args.source_manifest)
        protocol = json.loads((here / "PROTOCOL.json").read_bytes())
        need_version = protocol["qualification_environment"]
        if (not sys.flags.isolated or not sys.flags.no_site or sys.implementation.name != "cpython" or
                sys.version.split()[0] != need_version["python_version"] or
                str(Path(sys.executable).resolve()) != need_version["resolved_executable"] or
                record(Path(sys.executable).resolve())["sha256"] != need_version["executable_sha256"]):
            raise ValueError("fixed actual interpreter identity")
        requested = {"CPU": [20, 25], "AS": [256 << 20, 256 << 20],
                     "FSIZE": [1 << 20, 1 << 20], "NOFILE": [64, 64], "CORE": [0, 0]}
        for name, limits in requested.items():
            resource.setrlimit(getattr(resource, "RLIMIT_" + name), limits)
        actual = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name))) for name in requested}
        cpus = sorted(os.sched_getaffinity(0))
        if not cpus:
            raise ValueError("one allowed CPU required")
        os.sched_setaffinity(0, {cpus[0]})
        affinity = sorted(os.sched_getaffinity(0))
        write_json(root / "ADMISSION.json", {"role": "qualify", "source_commit": args.source_commit,
            "source_manifest": args.source_manifest, "python": sys.version,
            "executable": str(Path(sys.executable).resolve()), "requested_limits": requested,
            "actual_limits": actual, "affinity": affinity, "actual_nice": os.getpriority(os.PRIO_PROCESS, 0),
            "torch_or_numpy_imported": any(name in sys.modules for name in ("torch", "numpy"))})
        if actual != requested or len(affinity) != 1 or os.getpriority(os.PRIO_PROCESS, 0) != 15:
            raise ValueError("actual resource readback differs")
        def timeout(*_):
            raise TimeoutError("fixed pure qualification wall alarm")
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(30)
        from QUALIFY_PREFIX import qualify
        data = root / "data"
        data.mkdir(mode=0o700)
        result = qualify(data, (here / "CAPTURE.py").read_text())
        result.update(role="qualify", source_commit=args.source_commit,
            source_manifest=args.source_manifest, scope="Synthetic returned-byte retention only")
        write_json(data / "RESULT.json", result)
        passed = result.get("passed") is True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        try:
            write_json(root / "FAILURE.json", error)
        except BaseException as failure:
            report_error(finalization_errors, "failure_record", failure)
    finally:
        signal.alarm(0)
        process = {"role": "qualify", "status": "PASSED" if passed and error is None else "FAILED",
            "error": error, "wall_seconds": time.monotonic() - ENTERED,
            "finalization_errors": list(finalization_errors)}
        try:
            write_json(root / "PROCESS.json", process)
        except BaseException as failure:
            report_error(finalization_errors, "process_record", failure)
        files = {}
        try:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    files[str(path.relative_to(root))] = record(path)
        except BaseException as failure:
            report_error(finalization_errors, "inventory", failure)
        try:
            write_json(root / "FILE_MANIFEST.json", {"files": files, "finalization_errors": list(finalization_errors)})
        except BaseException as failure:
            report_error(finalization_errors, "manifest_record", failure)
    return 0 if passed and error is None and not finalization_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
