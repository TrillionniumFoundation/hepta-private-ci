"""SOURCE_ONLY bounded, create-only retention for the first constructed-joint run."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time

MIB = 1 << 20
FILE_CAP = 4 * MIB
TOTAL_CAP = 48 * MIB
FINAL_RESERVE = MIB
FRAME_CAP = 256 * 1024
MAGIC = b"HJCTX001"
MAX_FILES = 48


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


class Evidence:
    def __init__(self, root, started):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.started = started
        self.files = {}
        self.written = 0
        self.frame_count = 0
        self.event_count = 0
        self.streams = {}
        self.retention_errors = []
        self.last_phase = "CREATED"
        self.io_failed = False

    def clock(self):
        if time.monotonic() - self.started > 450:
            raise TimeoutError("fixed 450-second scientific soft deadline")

    def record_retention_failure(self, scope, error):
        row = {"scope": str(scope)[:256], "type": type(error).__name__,
               "message": str(error)[:2048]}
        if len(self.retention_errors) < 32:
            self.retention_errors.append(row)
        try:
            print(json.dumps({"retention_failure": row}, sort_keys=True),
                  file=sys.stderr, flush=True)
        except BaseException:
            pass

    def _write(self, name, raw, append=False, final=False):
        if (type(raw) is not bytes or not raw or Path(name).name != name
                or len(name.encode("utf-8")) > 128):
            raise ValueError("flat bounded retained file")
        if self.io_failed and not final:
            raise RuntimeError("retention already failed; no scientific continuation")
        old = self.files.get(name)
        if append != (old is not None):
            raise ValueError("create-only file or owned append")
        if old is None and len(self.files) >= MAX_FILES:
            raise RuntimeError("retained file count")
        previous = 0 if old is None else old["bytes"]
        limit = TOTAL_CAP if final else TOTAL_CAP - FINAL_RESERVE
        if (previous + len(raw) > FILE_CAP
                or self.written + len(raw) > limit):
            raise RuntimeError("per-file/total cap, final receipt reserve preserved")
        path = self.root / name
        fd, primary, close_error, wrote = None, None, None, 0
        try:
            flags = os.O_WRONLY | os.O_NOFOLLOW
            flags |= os.O_APPEND if append else os.O_CREAT | os.O_EXCL
            fd = os.open(path, flags, 0o600)
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_size != previous):
                raise ValueError("owned regular single-link exact-size destination")
            while wrote < len(raw):
                count = os.write(fd, raw[wrote:])
                if not 0 < count <= len(raw) - wrote:
                    raise OSError("short retention write")
                wrote += count
                self.written += count
            os.fsync(fd)
        except BaseException as error:
            primary = error
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    close_error = error
                    self.record_retention_failure("close:" + name, error)
        if primary is not None or close_error is not None:
            self.io_failed = True
            self.record_retention_failure("write:" + name, primary or close_error)
            raise primary or close_error
        try:
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_size != previous + len(raw)):
                raise ValueError("retained destination changed before readback")
            observed = path.read_bytes()
            if (len(observed) != previous + len(raw) or observed[previous:] != raw
                    or (old is not None and hashlib.sha256(observed[:previous]).hexdigest()
                        != old["sha256"])):
                raise ArithmeticError("full saved byte readback")
            self.files[name] = identity(observed)
            return {"file": name, **self.files[name]}
        except BaseException as error:
            self.io_failed = True
            self.record_retention_failure("readback:" + name, error)
            raise

    def document(self, name, value, final=False):
        if not name.endswith(".json"):
            raise ValueError("JSON document")
        raw = encoded(value)
        if len(raw) > (MIB if final else 512 * 1024):
            raise RuntimeError("document budget")
        return self._write(name, raw, final=final)

    def event(self, phase, payload):
        self.clock()
        if phase not in ("admission", "context_started", "table_complete",
                         "baselines_retained", "gradient_complete", "live_complete",
                         "context_complete", "final"):
            raise ValueError("frozen event phase")
        row = {"index": self.event_count, "phase": phase, "payload": payload}
        ref = self.json_row("EVENTS", row)
        self.event_count += 1
        self.last_phase = phase
        return ref

    def json_row(self, stream, value):
        if stream not in ("EVENTS", "BASELINES", "CONTEXTS"):
            raise ValueError("frozen journal streams")
        raw = encoded(value)
        if len(raw) > 128 * 1024:
            raise RuntimeError("complete row exceeds budget; no truncation")
        segment, used = self.streams.get(stream, (0, 0))
        if used and used + len(raw) > FILE_CAP:
            segment, used = segment + 1, 0
        if segment >= 8:
            raise RuntimeError("bounded journal segment count")
        name = stream + ".part" + str(segment).zfill(3) + ".jsonl"
        ref = self._write(name, raw, append=bool(used))
        self.streams[stream] = segment, used + len(raw)
        return {"file": name, "offset": used, "length": len(raw),
                "row_sha256": hashlib.sha256(raw).hexdigest(),
                "file_after": ref}

    def frame(self, ordinal, phase, raw):
        if (type(ordinal) is not int or not 0 <= ordinal < 64
                or phase not in ("prefix_before_backward", "live_after_backward")
                or type(raw) is not bytes or not 0 < len(raw) <= FRAME_CAP):
            raise ValueError("complete bounded context Tensor frame")
        expected = ordinal * 2 + int(phase == "live_after_backward")
        if self.frame_count != expected:
            raise ValueError("one pre/post frame per fixed context in order")
        name = "CONTEXT_TENSORS.part" + str(expected // 8).zfill(3) + ".bin"
        old = self.files.get(name)
        offset = 0 if old is None else old["bytes"]
        digest = hashlib.sha256(raw).digest()
        header = MAGIC + struct.pack("<IIQ", ordinal, expected % 2, len(raw)) + digest
        ref = self._write(name, header + raw, append=old is not None)
        self.frame_count += 1
        return {"file": name, "offset": offset, "header_bytes": len(header),
                "ordinal": ordinal, "phase": phase, "payload": identity(raw),
                "file_after": ref}

    def tensor_document(self, name, raw):
        if not name.endswith(".pt"):
            raise ValueError("complete private Tensor document")
        return self._write(name, raw)

    def snapshot(self):
        return {"files": dict(self.files), "physical_written_bytes": self.written,
                "frames_completed": self.frame_count, "events_completed": self.event_count,
                "last_phase": self.last_phase, "streams": dict(self.streams),
                "retention_errors": list(self.retention_errors),
                "io_failed": self.io_failed, "total_cap": TOTAL_CAP,
                "file_cap": FILE_CAP, "final_reserve": FINAL_RESERVE,
                "per_context_gradient_vectors_retained": False,
                "aggregate_gradient_complete_bytes_required": True}
