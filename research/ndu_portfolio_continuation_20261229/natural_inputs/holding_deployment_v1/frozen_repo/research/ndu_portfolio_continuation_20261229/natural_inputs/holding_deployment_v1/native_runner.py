"""One admitted bounded native process; diagnostic files survive every outcome."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from native_codec import OUTPUT_LIMIT, encode, parse


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)


class NativeFailure(RuntimeError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


class NativeRunner:
    def __init__(self, executable, expected_sha256):
        self.path = Path(executable).resolve(strict=True)
        self.expected = expected_sha256
        self.calls = 0
        self._verify()

    def _verify(self):
        if not self.path.is_file() or self.path.stat().st_size > 32*1024*1024:
            raise ValueError("bounded frozen native executable required")
        if sha(self.path.read_bytes()) != self.expected:
            raise ValueError("native binary identity changed")

    def solve(self, graph, directory):
        """No arguments; fixed native limits and TSV V1 stdin/stdout."""
        self._verify()
        root = Path(directory)
        root.mkdir(mode=0o700, exist_ok=False)
        raw = encode(graph)
        write(root/"input.tsv", raw)
        self.calls += 1
        began = time.perf_counter()
        result, error, code, timed_out = None, None, None, False
        stdout_path, stderr_path = root/"stdout.tsv", root/"stderr.log"
        with os.fdopen(os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stdout:
            with os.fdopen(os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stderr:
                process = None
                try:
                    process = subprocess.Popen([str(self.path)], stdin=subprocess.PIPE, stdout=stdout,
                                               stderr=stderr, start_new_session=True)
                    process.communicate(raw, timeout=45)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5)
                except OSError as exc:
                    error = "native launch or stdin I/O failure: " + str(exc)[:256]
                    if process is not None and process.poll() is None:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=5)
                code = None if process is None else process.returncode
        wall = time.perf_counter()-began
        stdout_bytes, stderr_bytes = stdout_path.stat().st_size, stderr_path.stat().st_size
        if error is not None:
            pass
        elif timed_out or code != 0:
            error = "native external timeout" if timed_out else "native nonzero exit"
        elif stdout_bytes > OUTPUT_LIMIT or stderr_bytes > 1_048_576:
            error = "native output admission bound"
        else:
            try:
                result = parse(stdout_path.read_bytes(), graph, raw)
                self._verify()
            except (ValueError, UnicodeError, OSError) as exc:
                error = str(exc)
        receipt = dict(schema="hepta.completion-native-invocation.v1", executable_sha256=self.expected,
            argv_has_options=False, stdin_sha256=sha(raw), stdin_bytes=len(raw),
            stdout_sha256=sha(stdout_path.read_bytes()) if stdout_bytes <= OUTPUT_LIMIT else None,
            stdout_bytes=stdout_bytes,
            stderr_sha256=sha(stderr_path.read_bytes()) if stderr_bytes <= 1_048_576 else None,
            stderr_bytes=stderr_bytes, returncode=code, external_timeout=timed_out,
            external_deadline_seconds=45, wall_seconds=wall, error=error,
            completed_operations=None if result is None else result["completed_operations"],
            numerical_gate_passed=None if result is None else result["numerical_gate_passed"],
            execution_authority_from_native=False)
        write(root/"NATIVE_RECEIPT.json", (json.dumps(receipt, sort_keys=True, indent=2)+"\n").encode())
        if error is not None:
            raise NativeFailure(error, receipt)
        return result, receipt
