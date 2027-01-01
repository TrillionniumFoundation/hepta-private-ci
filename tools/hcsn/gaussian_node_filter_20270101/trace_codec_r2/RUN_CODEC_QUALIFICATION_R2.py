"""Single codec-only qualification launcher; no scientific algorithm calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time
import traceback

START = time.monotonic()
ACTIVE = None


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, raw):
    with path.open("xb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    path.chmod(0o600)


def need(ok, label):
    if not ok:
        raise RuntimeError(label)


def guard():
    need(time.monotonic() - START < 72, "outer custody wall limit")


def main():
    global ACTIVE
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_raw = args.protocol.read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == args.protocol_sha256, "protocol identity")
    protocol = json.loads(protocol_raw)
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode, "isolated entry")
    for name, expected in protocol["sources"].items():
        path = root / name
        need(path.is_file() and not path.is_symlink(), "ordinary source")
        need(identity(path.read_bytes()) == expected, "source before")
    need(args.input.is_file() and not args.input.is_symlink(), "ordinary input")
    need(identity(args.input.read_bytes()) == protocol["actual_input"], "input before")
    output = args.output.resolve()
    need(shutil.disk_usage(output.parent).free >= 96 * 1024**2, "96 MiB preparation disk guard")
    output.mkdir(mode=0o700)
    argv = [sys.executable, "-I", "-S", "-B", str(root / "qualify_codec.py"),
            "--protocol", str(args.protocol.resolve()), "--input", str(args.input.resolve()),
            "--output", str(output / "raw")]
    save(output / "REQUEST.private.json", encode({
        "argv": argv, "protocol": identity(protocol_raw), "automatic_retries": 0,
        "scientific_calls_planned": 0, "child_timeout_seconds": 65,
        "outer_wall_seconds": 75, "descendant_isolation_qualified": False}))
    def stopped(number, _frame):
        raise InterruptedError("outer signal " + str(number))
    signal.signal(signal.SIGTERM, stopped)
    signal.signal(signal.SIGINT, stopped)
    signal.signal(signal.SIGALRM, stopped)
    signal.setitimer(signal.ITIMER_REAL, 72)
    child_exit = None
    timeout = False
    accepted = False
    error = None
    try:
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            ACTIVE = subprocess.Popen(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=stdout,
                                      stderr=stderr, start_new_session=False)
            try:
                child_exit = ACTIVE.wait(timeout=65)
            except subprocess.TimeoutExpired:
                timeout = True
                ACTIVE.kill()
                child_exit = ACTIVE.wait(timeout=3)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        need(not timeout and child_exit == 0, "child did not finish successfully")
        need(all((output / name).stat().st_size <= 1024**2 for name in ("stdout.log", "stderr.log")),
             "outer log byte cap")
        raw = output / "raw"
        need(not (raw / "FAILURE.json").exists(), "child failure artifact")
        result = json.loads((raw / "RESULT.json").read_bytes())
        closed = json.loads((raw / "CLOSED.json").read_bytes())
        need(result["accepted"] is True and closed["accepted"] is True, "child result acceptance")
        need(result["check_count"] == protocol["expected_checks"] == 450, "complete codec checks")
        need(len(result["checks"]) == 450 and all(r["passed"] is True for r in result["checks"]),
             "all checks passed")
        need(result["scientific_calls"] == result["scientific_imports"] == 0, "codec-only scope")
        need(identity((raw / "CODEC_RAW.zip").read_bytes()) == closed["archive"], "closed archive")
        need(all(identity((root / n).read_bytes()) == v for n, v in protocol["sources"].items()),
             "source after")
        need(identity(args.input.read_bytes()) == protocol["actual_input"], "input after")
        rows = []
        for path in sorted(output.rglob("*")):
            need(not path.is_symlink(), "no artifact symlinks")
            if path.is_file():
                with path.open("rb") as file:
                    data = file.read()
                    os.fsync(file.fileno())
                rows.append(dict(path=path.relative_to(output).as_posix(), **identity(data)))
        need(sum(row["bytes"] for row in rows) <= 66 * 1024**2, "outer aggregate byte cap")
        save(output / "OUTPUT_MANIFEST.private.json", encode({"files": rows}))
        accepted = True
    except BaseException:
        error = traceback.format_exc()
        if ACTIVE is not None and ACTIVE.poll() is None:
            try:
                ACTIVE.kill()
                child_exit = ACTIVE.wait(timeout=3)
            except BaseException:
                error += "\ncleanup:\n" + traceback.format_exc()
        save(output / "OUTER_FAILURE.private.json", encode({
            "accepted": False, "traceback": error, "child_exit": child_exit,
            "child_timeout": timeout, "scientific_calls": 0, "no_retry": True}))
    terminal = {
        "schema": "hepta.trace-codec.outer-terminal.r2",
        "accepted": accepted, "outer_exit": 0 if accepted else 1,
        "child_exit": child_exit, "child_timeout": timeout, "scientific_calls": 0,
        "protocol": identity(protocol_raw), "source_identity": protocol["sources"],
        "elapsed_before_terminal_seconds": time.monotonic() - START,
        "descendant_isolation_qualified": False, "requires_actual_outer_exit": True,
    }
    save(output / "OUTER_TERMINAL.private.json", encode(terminal))
    for directory in sorted((p for p in output.rglob("*") if p.is_dir()), reverse=True):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        os.fsync(fd)
        os.close(fd)
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)
    guard()
    print(json.dumps({"accepted": accepted, "child_exit": child_exit,
                      "scientific_calls": 0, "checks": 450 if accepted else None}, sort_keys=True), flush=True)
    guard()
    signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
