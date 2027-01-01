"""New three-group host profile; the original qualified binary and per-call limits are unchanged."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BINARY_PIN = {
    "bytes": 23738064,
    "sha256": "16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2",
}


def file_identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular frozen native binary")
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("native binary changed during read")
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def private_write(path, raw):
    with Path(path).open("xb") as stream:
        os.chmod(path, 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


class CopyStochasticRunner:
    def __init__(self, binary, directory):
        source = Path(binary)
        if source.is_symlink():
            raise ValueError("native path cannot be a symbolic link")
        self.binary = source.resolve(strict=True)
        if file_identity(self.binary) != BINARY_PIN:
            raise ValueError("qualified stochastic native identity")
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.attempts = self.started = self.completed = 0
        self.records = []

    def run(self, raw):
        if type(raw) is not bytes or not 0 < len(raw) <= 2_097_152 or self.attempts >= 3:
            raise ValueError("at most three explicitly priced native comparison groups")
        if len(os.sched_getaffinity(0)) != 1:
            raise ValueError("one actual CPU required")
        if file_identity(self.binary) != BINARY_PIN:
            raise ValueError("native changed before launch")
        index = self.attempts
        directory = self.directory / ("%02d" % index)
        directory.mkdir(mode=0o700)
        private_write(directory / "INPUT.tsv", raw)
        row = {"group": index, "input_sha256": hashlib.sha256(raw).hexdigest(),
               "spawn_attempted": False, "started": False, "returncode": None,
               "native_completed_work": None, "status": "PREPARED", "retention_errors": []}
        self.records.append(row)
        stdout = stderr = b""
        process = None
        primary = None
        started = time.perf_counter()
        try:
            self.attempts += 1
            row["spawn_attempted"] = True
            process = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=False)
            self.started += 1
            row["started"] = True
            stdout, stderr = process.communicate(input=raw, timeout=45)
            row["returncode"] = process.returncode
            if len(stdout) > 8_388_608 or len(stderr) > 65536:
                raise ValueError("native output cap; originals retained")
            if process.returncode != 0:
                raise RuntimeError("qualified native returned nonzero")
            if file_identity(self.binary) != BINARY_PIN:
                raise ValueError("native binary changed after execution")
            row["status"] = "RETURNED"
            self.completed += 1
            return stdout
        except BaseException as error:
            primary = error
            row.update(status="FAILED", error_type=type(error).__name__, error=str(error)[:1024])
            if process is not None:
                try:
                    if process.poll() is None:
                        process.kill()
                except BaseException as cleanup:
                    row["retention_errors"].append("kill:" + type(cleanup).__name__)
                try:
                    stdout, stderr = process.communicate(timeout=5)
                    row["returncode"] = process.returncode
                except BaseException as cleanup:
                    row["retention_errors"].append("cleanup:" + type(cleanup).__name__)
            raise
        finally:
            row["wall_seconds"] = time.perf_counter() - started
            # The pinned Rust probe does not spawn child processes. External transport
            # must still enforce the whole-tree deadline and complete its own cleanup.
            first_retention_error = None
            for name, data in (("OUTPUT.tsv", stdout), ("stderr.log", stderr)):
                try:
                    private_write(directory / name, data)
                    row[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                except BaseException as error:
                    row["retention_errors"].append(name + ":" + type(error).__name__)
                    first_retention_error = first_retention_error or error
            try:
                private_write(directory / "RECEIPT.json",
                    (json.dumps(row, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
            except BaseException as error:
                first_retention_error = first_retention_error or error
            if primary is None and first_retention_error is not None:
                raise first_retention_error


    def accept_validation(self, result):
        """Append validation evidence without rewriting the raw process receipt."""
        from shared_capture_conditional_selector_v1.conditional_values import GroupValue
        if type(result) is not GroupValue or not self.records:
            raise ValueError("actual parsed native group")
        row = self.records[-1]
        if (row["status"] != "RETURNED" or row["input_sha256"] != result.input_sha256
                or row["OUTPUT.tsv"]["sha256"] != result.output_sha256
                or row["native_completed_work"] is not None):
            raise ValueError("native process/validation crosslink")
        record = {"schema": "hepta.conditional-native-validation.v1",
                  "input_sha256": result.input_sha256, "output_sha256": result.output_sha256,
                  "native_completed_work": result.native_work, "authority": "DENY_ALL"}
        raw = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
        private_write(self.directory / ("%02d" % row["group"]) / "VALIDATION.json", raw)
        row["native_completed_work"] = result.native_work
        row["validation_receipt_sha256"] = hashlib.sha256(raw).hexdigest()
