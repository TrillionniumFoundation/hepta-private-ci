"""SOURCE_ONLY local qualification owner. Execute only after root source review."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent


def pin(path, cap):
    before = path.stat()
    if not path.is_file() or path.is_symlink() or not 0 <= before.st_size <= cap:
        raise ValueError("bounded regular source")
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as source:
        while True:
            block = source.read(65536)
            if not block:
                break
            total += len(block)
            if total > cap:
                raise ValueError("source grew beyond cap")
            digest.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("source identity changed")
    return {"bytes": total, "sha256": digest.hexdigest()}


def write_new(path, value, cap):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
    if len(raw) > cap:
        raise ValueError("qualification retention cap")
    with path.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stop(signum, frame):
    raise RuntimeError("qualification signal " + str(signum))


def main():
    if len(sys.argv) != 2 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("one exact source-freeze SHA argument and -I -S -B")
    for kind, limits in ((resource.RLIMIT_CPU, (30, 40)),
                         (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                         (resource.RLIMIT_FSIZE, (524288, 524288)),
                         (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, limits)
    for signum in (signal.SIGTERM, signal.SIGXCPU, signal.SIGALRM):
        signal.signal(signum, stop)
    signal.alarm(55)
    freeze_path = ROOT / "SOURCE_FREEZE.json"
    frozen_pin = pin(freeze_path, 16384)
    if frozen_pin["sha256"] != sys.argv[1]:
        raise ValueError("source-freeze pin")
    freeze = json.loads(freeze_path.read_bytes())
    if any(Path(name).name != name for name in freeze["code"]):
        raise ValueError("direct source members")
    entries = [(ROOT / name, expected, 65536) for name, expected in freeze["code"].items()]
    entries += [(Path(row["path"]), row["pin"], 8 << 20) for row in freeze["preserved_originals"]]
    if len(entries) > 20:
        raise ValueError("source entry cap")
    before = {str(path): pin(path, cap) for path, _, cap in entries}
    if any(before[str(path)] != expected for path, expected, _ in entries):
        raise ValueError("complete source/original byte pin")
    actual = ROOT / "actual_integer_v1"
    actual.mkdir(mode=0o700)
    write_new(actual / "START.json", {"scope": "SYNTHETIC_INTEGER_ONLY_NOT_HIA", "sources": before}, 16384)
    journal, counts, error, after = {}, {}, None, {}
    began = time.monotonic_ns()
    try:
        sys.path.insert(0, str(ROOT))
        from qualify_integer_affine import run
        counts = run(journal)
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)[:4096]}
    finally:
        try:
            after = {str(path): pin(path, cap) for path, _, cap in entries}
            if after != before or pin(freeze_path, 16384) != frozen_pin:
                raise ValueError("source or original changed")
        except BaseException as failure:
            error = error or {"type": type(failure).__name__, "message": str(failure)[:4096]}
    report = {"schema": "hepta.hia-integer-affine.local-qualification.v1",
              "status": "PASS" if error is None else "FAILED", "first_error": error,
              "scope": "FINITE_SYNTHETIC_INTEGER_REFERENCE_NOT_HIA_EXECUTION",
              "model_calls": 0, "H_calls": 0, "HIA_runs": 0, "original_exact_kernel_calls": 0,
              "sources_before": before, "sources_after": after, "counts": counts,
              "all_rows": journal, "elapsed_ns": str(time.monotonic_ns() - began)}
    result_pin = write_new(actual / "RESULT.json", report, 524288)
    print(json.dumps({"status": report["status"], "result": result_pin, "counts": counts}, sort_keys=True))
    signal.alarm(0)
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
