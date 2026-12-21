"""Pinned diagnostic entry; resource enforcement is set by the parent."""
import hashlib, json, os, sys, time, traceback
from pathlib import Path
sys.dont_write_bytecode = True


def create(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(raw); f.flush(); os.fsync(fd)
    finally:
        os.close(fd)


def main():
    path = Path(sys.argv[1]); expected = sys.argv[2]
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen protocol SHA")
    p = json.loads(raw)
    for pin in p["source_pins"].values():
        b = Path(pin["path"]).read_bytes()
        if len(b) != pin["bytes"] or hashlib.sha256(b).hexdigest() != pin["sha256"]:
            raise ValueError("whole pinned source")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from occupancy_guard import install
    guard, denied = install()
    allowed = Path(p["execution_root"]).resolve()
    def io_audit(event, args):
        if event != "open" or not args or isinstance(args[0], int):
            return
        q = str(args[0])
        if "fresh6" in q.lower():
            denied.append("Fresh6 open"); raise PermissionError("Fresh6 excluded")
        flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
        mode = args[1] if len(args) > 1 and isinstance(args[1], str) else ""
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) or any(x in mode for x in "wax+"):
            if not Path(q).resolve().is_relative_to(allowed):
                denied.append("write outside private output"); raise PermissionError("historical inputs immutable")
    sys.addaudithook(io_audit)
    create(Path.cwd() / "ENTRY_BEFORE.json", dict(scientific_key=p["scientific_key"], protocol_sha256=expected, pid=os.getpid(), guard=guard))
    result = None
    try:
        from occupancy_worker import run
        result = run(p, dict(path=str(path), bytes=len(raw), sha256=expected), guard, denied)
        code = 0 if result.get("scientific_completed") is True else 2
        error = None
    except BaseException as exc:
        code, error = 2, dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    create(Path.cwd() / "ENTRY_RESULT.json", dict(scientific_completed=bool(result and result.get("scientific_completed")), entry_exit_code=code, error=error, runtime_denials_observed=denied, process_cpu_seconds=time.process_time(), parent_wait4_required=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
