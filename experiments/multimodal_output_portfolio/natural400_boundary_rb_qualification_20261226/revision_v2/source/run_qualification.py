"""One bounded first qualification; all candidate imports follow source admission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--role", choices=("qualify", "io"), default="qualify")
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--published-commit", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    expected = args.source_manifest
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("Explicit complete source SHA256")
    if len(args.published_commit) != 40 or any(c not in "0123456789abcdef" for c in args.published_commit):
        raise ValueError("Actual published immutable commit")
    raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Child source manifest admission failed before candidate imports")
    manifest = json.loads(raw)
    if {p.name for p in source.iterdir()} != set(manifest["files"]) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("Child source closure differs")
    for name, identity in manifest["files"].items():
        if Path(name).name != name:
            raise ValueError("Single source filename")
        value = (source / name).read_bytes()
        if {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()} != identity:
            raise ValueError("Child source bytes differ before candidate imports")
    sys.path.insert(0, str(source))
    from qualified_io import Store, CONTROL_RESERVE, create_json, encode, file_manifest
    store = Store(Path(args.output).resolve())
    error, finalization_errors, returned = None, [], None
    try:
        executable = Path(sys.executable).resolve()
        limits = {"cpu": resource.getrlimit(resource.RLIMIT_CPU),
                  "address_space": resource.getrlimit(resource.RLIMIT_AS),
                  "file_size": resource.getrlimit(resource.RLIMIT_FSIZE)}
        threads = {name: os.environ.get(name) for name in
                   ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
        admission = {"source_manifest_sha256": expected, "published_commit": args.published_commit,
                     "source_members": len(manifest["files"]), "executable": str(executable),
                     "executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
                     "python": sys.version, "platform": sys.platform, "pid": os.getpid(),
                     "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                     "dont_write_bytecode": sys.dont_write_bytecode,
                     "limits": limits, "threads": threads,
                     "nice": os.getpriority(os.PRIO_PROCESS, 0),
                     "role": args.role, "retry": 0}
        store.put("ADMISSION.json", admission)
        if (limits["cpu"] != (40, 45)
                or limits["address_space"] != (256 * 1024 * 1024,) * 2
                or limits["file_size"] != (32 * 1024 * 1024,) * 2
                or any(value != "1" for value in threads.values())
                or not sys.flags.isolated or not sys.flags.no_site
                or not sys.dont_write_bytecode or admission["nice"] < 15):
            raise ValueError("Actual bounded runtime differs")
        if args.role == "qualify":
            from backend_identity import describe
            store.put("MATH_BACKEND.json", describe())
            from qualify_cases import run
        else:
            from qualify_io import run
        returned = run(store)
        returned["qualification_role"] = args.role
        store.put("RESULT.json", returned)
        store.check_time()
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc),
                 "traceback": traceback.format_exc()}
    finally:
        try:
            store.close()
        except BaseException as exc:
            finalization_errors.append({"operation": "close_journal", "type": type(exc).__name__,
                                        "message": str(exc), "traceback": traceback.format_exc()})
    control = {"error": error, "finalization_errors": finalization_errors,
               "status": "PASSED" if error is None and not finalization_errors and returned is not None else "FAILED",
               "source_manifest_sha256": expected, "published_commit": args.published_commit,
               "qualification_role": args.role, "storage": store.counters(),
               "operation_counts": getattr(store, "operation_counts", None),
               "actual_process_exit_is_authoritative": True}
    control_raw = encode(control)
    control_identity = {"bytes": len(control_raw), "sha256": hashlib.sha256(control_raw).hexdigest()}
    mf = file_manifest(store.root)
    mf["files"]["PROCESS.json"] = control_identity
    if error is not None or finalization_errors:
        mf["files"]["FAILURE.json"] = control_identity
    if len(encode(mf)) + len(control_raw) * (2 if error or finalization_errors else 1) > CONTROL_RESERVE:
        raise RuntimeError("Combined control reserve exceeded; existing prefix remains")
    create_json(store.root / "PROCESS.json", control)
    if error is not None or finalization_errors:
        create_json(store.root / "FAILURE.json", control)
    create_json(store.root / "FILE_MANIFEST.json", mf)
    print(json.dumps({"status": control["status"], "source": expected,
                      "cases_passed": (getattr(store, "operation_counts", {}) or {}).get("cases_passed", 0)},
                     sort_keys=True), flush=True)
    return 0 if control["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
