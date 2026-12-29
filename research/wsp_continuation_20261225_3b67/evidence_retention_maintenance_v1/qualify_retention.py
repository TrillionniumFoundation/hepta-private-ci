"""First synthetic maintenance qualification. No scientific modules are imported."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import traceback

STARTED = time.monotonic()
PROFILE = "hepta.evidence-retention-maintenance.synthetic.v1"
EXPECTED_EXECUTABLE_SHA256 = "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def source_identity(source, expected):
    raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("The published maintenance manifest differs")
    manifest = json.loads(raw)
    paths = {str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()}
    if paths != set(manifest["files"]) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("The exact published source file set differs")
    for name, wanted in manifest["files"].items():
        path = source / name
        if path.is_symlink() or identity(path.read_bytes()) != wanted:
            raise ValueError("A maintenance source member differs: " + name)
    return identity(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    journal_path = args.output / "JOURNAL.jsonl"
    sequence = 0

    def journal(stage, **values):
        nonlocal sequence
        raw = (json.dumps({"sequence": sequence, "stage": stage, **values},
                          sort_keys=True, allow_nan=False) + "\n").encode()
        with journal_path.open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        sequence += 1

    def deadline(_signal, _frame):
        raise TimeoutError("Fixed 20-second synthetic child deadline reached")

    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 20.0 - (time.monotonic() - STARTED)))
    try:
        journal("before_admission", profile=PROFILE, source_commit=args.source_commit)
        if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
            raise ValueError("A full immutable publication commit is required")
        source = Path(__file__).resolve().parent
        binding = source_identity(source, args.manifest_sha256)
        executable = Path(sys.executable).resolve()
        environment = {"implementation": platform.python_implementation(),
                       "version": platform.python_version(), "executable": str(executable),
                       "executable_identity": identity(executable.read_bytes()),
                       "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                       "dont_write_bytecode": sys.dont_write_bytecode}
        if (environment["implementation"] != "CPython" or environment["version"] != "3.12.16"
                or environment["executable_identity"]["sha256"] != EXPECTED_EXECUTABLE_SHA256
                or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
            raise ValueError("The fixed local stdlib interpreter differs")
        save(args.output / "ADMISSION.json", {"profile": PROFILE, "source_commit": args.source_commit,
             "manifest": binding, "environment": environment, "scientific_input_reads": 0})
        # This is the first import of the new helpers. No old replay entry is imported.
        sys.path.insert(0, str(source))
        from qualify_head_returns import run as heads
        from qualify_process_retention import run as processes
        (args.output / "head_cases").mkdir()
        head_result = heads(args.output / "head_cases", journal)
        save(args.output / "HEAD_CASES.json", head_result)
        (args.output / "process_cases").mkdir()
        process_result = processes(args.output / "process_cases", journal)
        save(args.output / "PROCESS_CASES.json", process_result)
        after = source_identity(source, args.manifest_sha256)
        forbidden = sorted(n for n in sys.modules if n.split(".")[0] in ("torch", "numpy"))
        journal("all_cases_returned_before_final_assertions", head_cases=len(head_result["cases"]),
                process_cases=len(process_result["cases"]), unexpected_imports=forbidden)
        assert len(head_result["cases"]) == 10 and len(process_result["cases"]) == 4
        assert not forbidden and after == binding
        result = {"profile": PROFILE, "passed": True, "source_commit": args.source_commit,
                  "manifest": binding, "head_cases": 10, "process_cases": 4,
                  "Popen_attempts": 4, "returned_Popen_handles": 3,
                  "old_72_head_calls": 0, "old_592_record_replays": 0,
                  "model_calls": 0, "native_calls": 0, "scientific_input_reads": 0,
                  "wall_seconds": time.monotonic() - STARTED,
                  "scope": "Synthetic retention and termination only; not real Torch or WSP replay validation"}
        save(args.output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True))
    except BaseException as error:
        save(args.output / "FAILURE.json", {"type": type(error).__name__, "message": str(error),
             "traceback": traceback.format_exc(), "wall_seconds": time.monotonic() - STARTED})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        files = {str(p.relative_to(args.output)): identity(p.read_bytes())
                 for p in sorted(args.output.rglob("*")) if p.is_file()}
        save(args.output / "FILE_MANIFEST.json", {"files": files, "completion_is_not_inferred_from_manifest": True})


if __name__ == "__main__":
    main()
