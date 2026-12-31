"""Single child entry point; called only by the reviewed bounded operator."""
import json
import os
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE))
FORBIDDEN = {"numpy", "torch", "scipy", "transformers", "safetensors", "laya"}
MAX_RESULT_BYTES = 262144


def guard(result_path, observations):
    def audit(event, args):
        if event == "import" and str(args[0]).split(".")[0] in FORBIDDEN:
            observations["forbidden_import_attempts"] += 1
            raise RuntimeError("SCIENTIFIC_IMPORT_FORBIDDEN")
        if event in ("subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec", "socket.__new__"):
            observations["process_or_network_attempts"] += 1
            raise RuntimeError("EXTRA_PROCESS_OR_NETWORK_FORBIDDEN")
        if event == "open":
            path = args[0]
            mode, flags = args[1], args[2]
            if isinstance(path, (str, bytes, os.PathLike)):
                target = Path(os.fsdecode(path)).resolve()
                if target.suffix.lower() == ".npz":
                    observations["npz_open_attempts"] += 1
                    raise RuntimeError("NPZ_READ_FORBIDDEN")
                writing = (isinstance(mode, str) and any(x in mode for x in "wax+")) or (
                    isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
                if writing and target != result_path:
                    raise RuntimeError("UNDECLARED_FILE_WRITE")
    sys.addaudithook(audit)


def main():
    if len(sys.argv) != 2:
        raise ValueError("Expected one result pathname")
    result_path = Path(sys.argv[1]).resolve()
    if result_path.exists() or not result_path.parent.is_dir():
        raise ValueError("Fresh result path required")
    observations = {"forbidden_import_attempts": 0, "process_or_network_attempts": 0, "npz_open_attempts": 0}
    guard(result_path, observations)
    start = time.monotonic()
    result = {"passed": False}
    try:
        from qualification_cases import run_cases
        result = run_cases()
        observed_forbidden = sorted(name for name in sys.modules if name.split(".")[0] in FORBIDDEN)
        result["observed_forbidden_modules"] = observed_forbidden
        if observed_forbidden or any(observations.values()):
            result["passed"] = False
    except BaseException as error:
        result.update(passed=False, child_error_type=type(error).__name__, child_error=str(error)[:512])
    result.update(guard_observations=observations, body_wall_seconds=time.monotonic() - start,
                  scope="one new standard-library rational qualification; no native model or old suite")
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if len(raw) > MAX_RESULT_BYTES:
        raise ValueError("Control result exceeds cap")
    try:
        with result_path.open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("Short controls write")
    except BaseException:
        # One attempt, no overwrite. Exit is failure even if controls themselves passed.
        if sys.stdout.buffer.write(raw) != len(raw):
            raise OSError("Short controls stdout fallback")
        sys.stdout.buffer.flush()
        return 1
    return 0 if result.get("passed") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
