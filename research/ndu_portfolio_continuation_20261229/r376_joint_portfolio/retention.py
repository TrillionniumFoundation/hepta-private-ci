"""Create-only scientific files with charged reservations and observed partial writes."""
import hashlib
import json
import os

FILE_CAP = 4 * 1024 * 1024
TOTAL_CAP = 24 * 1024 * 1024
FINAL_NAMES = ("RESULT.json", "FINAL.json")
FINAL_RESERVE = len(FINAL_NAMES) * FILE_CAP


def error_record(stage, error):
    try:
        message = str(error)[:2048]
    except BaseException as formatting:
        message = "<unavailable: " + type(formatting).__name__ + ">"
    return {"stage": stage, "type": type(error).__name__, "message": message}


class RetainedOutput:
    def __init__(self, directory):
        self.directory = directory
        self.retained = {}
        self.attempts = {}
        self.data_reserved = 0
        self.final_reserved = 0

    def snapshot(self):
        return json.loads(json.dumps({
            "schema": "ndu.scientific-output-reservations.v1",
            "file_cap": FILE_CAP, "total_cap": TOTAL_CAP,
            "terminal_reserved_capacity": FINAL_RESERVE,
            "data_reserved_upper_bytes": self.data_reserved,
            "final_reserved_upper_bytes": self.final_reserved,
            "all_files_reserved_upper_bytes": self.data_reserved + self.final_reserved,
            "observed_write_return_bytes": sum(r["write_return_bytes"] for r in self.attempts.values()),
            "successful_files": self.retained,
            "attempts": self.attempts,
            "scope": "exclusive scientific output directory; no provider or owner files",
        }, sort_keys=True, allow_nan=False))

    def write(self, name, value):
        if not isinstance(name, str) or not name or "/" in name or "\\" in name or name in (".", ".."):
            raise ValueError("ordinary output basename required")
        if name in self.attempts:
            raise ValueError("output attempt cannot overwrite or retry: " + name)
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        size = len(raw)
        if size > FILE_CAP:
            raise RuntimeError("single scientific output exceeds four MiB")
        final = name in FINAL_NAMES
        if not final and self.data_reserved + size > TOTAL_CAP - FINAL_RESERVE:
            raise RuntimeError("ordinary output would consume reserved terminal capacity")
        # Charge the full possible file before any creation; failed reservations are never refunded.
        if final:
            self.final_reserved += size
        else:
            self.data_reserved += size
        row = {"expected_bytes": size, "expected_sha256": hashlib.sha256(raw).hexdigest(),
               "final_file": final, "status": "RESERVED", "write_return_bytes": 0,
               "observed_file_size": None, "readback_matches": False, "close_returned": False,
               "errors": []}
        self.attempts[name] = row
        fd, primary = None, None
        try:
            fd = os.open(self.directory / name, os.O_RDWR | os.O_CREAT | os.O_EXCL
                         | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            row["status"] = "CREATED"
            while row["write_return_bytes"] < size:
                count = os.write(fd, raw[row["write_return_bytes"]:])
                if type(count) is not int or not 0 < count <= size-row["write_return_bytes"]:
                    raise OSError("invalid partial-write return")
                row["write_return_bytes"] += count
            os.fsync(fd)
            os.lseek(fd, 0, os.SEEK_SET)
            pieces, count = [], 0
            while count <= size:
                part = os.read(fd, min(65536, size+1-count))
                if not part:
                    break
                pieces.append(part)
                count += len(part)
            if b"".join(pieces) != raw:
                raise IOError("same-descriptor full output readback differs")
            row["readback_matches"] = True
        except BaseException as error:
            primary = error
            row["errors"].append(error_record("create_write_sync_readback", error))
        finally:
            if fd is not None:
                try:
                    row["observed_file_size"] = os.fstat(fd).st_size
                    if row["observed_file_size"] > size:
                        raise IOError("owned output exceeded its full reserved size")
                except BaseException as error:
                    row["errors"].append(error_record("observe_file_size", error))
                    if primary is None:
                        primary = error
                try:
                    os.close(fd)
                    row["close_returned"] = True
                except BaseException as error:
                    row["errors"].append(error_record("close", error))
                    if primary is None:
                        primary = error
        if primary is not None:
            row["status"] = "FAILED_PARTIAL_OR_UNCONFIRMED"
            raise primary
        if row["observed_file_size"] != size:
            row["status"] = "FAILED_SIZE"
            raise IOError("complete file size differs from reservation")
        row["status"] = "COMPLETE"
        found = {"bytes": size, "sha256": row["expected_sha256"]}
        self.retained[name] = found
        return found
