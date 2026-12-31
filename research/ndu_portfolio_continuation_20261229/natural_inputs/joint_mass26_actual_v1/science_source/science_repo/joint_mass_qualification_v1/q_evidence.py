"""Create-only originals and first-primary retention for the fixed run."""

import hashlib
import os
from pathlib import Path
import re
import stat
import traceback

from .q_contract import ALLOWED_FILES, FILE_CAP, SCIENCE_FILE_CAP, SCIENCE_TOTAL_CAP
from .q_wire import raw_json


class Failure:
    def __init__(self):
        self.primary = None
        self.traceback = None
        self.stage = None
        self.secondary = []
        self.noted_secondary = 0

    def remember(self, stage, error):
        if self.primary is None:
            self.primary, self.traceback, self.stage = error, error.__traceback__, stage
        elif error is not self.primary:
            self.secondary.append((stage, error, error.__traceback__))

    def _describe(self, stage, error, tb):
        row = {"stage": stage, "module": type(error).__module__,
               "type": type(error).__qualname__}
        try:
            row["message"] = str(error)[:4096]
        except BaseException as diagnostic:
            row["message"] = None
            row["message_failure"] = type(diagnostic).__qualname__
        try:
            text = "".join(traceback.format_exception(type(error), error, tb))
            row["traceback"] = text[:32768]
            row["traceback_truncated"] = len(text) > 32768
        except BaseException as diagnostic:
            row["traceback"] = None
            row["traceback_failure"] = type(diagnostic).__qualname__
        return row

    def snapshot(self):
        return {
            "primary": (None if self.primary is None else
                        self._describe(self.stage, self.primary, self.traceback)),
            "secondary": [self._describe(*row) for row in self.secondary],
        }

    def raise_first(self):
        if self.primary is not None:
            for stage, error, _ in self.secondary[self.noted_secondary:]:
                self.noted_secondary += 1
                try:
                    self.primary.add_note("secondary " + stage + ": " + type(error).__qualname__)
                except BaseException:
                    pass
            raise self.primary.with_traceback(self.traceback)


def read_bytes(path, limit=FILE_CAP, clock=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    failure = Failure()
    parts, total = [], 0
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("REGULAR_FILE_REQUIRED")
        while True:
            if clock is not None:
                clock.check()
            block = os.read(fd, min(65536, limit + 1 - total))
            if not block:
                break
            total += len(block)
            if total > limit:
                raise ValueError("READ_BYTE_CAP")
            parts.append(block)
    except BaseException as error:
        failure.remember("read", error)
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            failure.remember("read.close", error)
    failure.raise_first()
    return b"".join(parts)


class Evidence:
    def __init__(self, directory):
        requested = Path(directory).absolute()
        if re.fullmatch("[A-Za-z0-9_./-]{1,512}", str(requested)) is None:
            raise ValueError("FIXED_OUTPUT_ROOT_PATH_DOMAIN")
        parent = requested.parent.resolve(strict=True)
        if requested.parent != parent:
            raise ValueError("OUTPUT_PARENT_SYMLINK")
        self.root = parent / requested.name
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.created = set()
        self.written_bytes = 0
        self.identities = {}

    def path(self, relative):
        if type(relative) is not str or relative not in ALLOWED_FILES:
            raise ValueError("OUTPUT_NOT_DECLARED")
        path = self.root / relative
        current = self.root
        for part in Path(relative).parts[:-1]:
            current = current / part
            current.mkdir(mode=0o700, exist_ok=True)
            if current.is_symlink() or not current.is_dir():
                raise ValueError("OUTPUT_DIRECTORY_TYPE")
        if path.is_symlink():
            raise ValueError("OUTPUT_SYMLINK")
        return path

    def put(self, relative, value, clock=None):
        if clock is not None:
            clock.check()
        raw = raw_json(value)
        if (len(raw) > FILE_CAP or relative in self.created
                or len(self.created) + 1 > SCIENCE_FILE_CAP
                or self.written_bytes + len(raw) > SCIENCE_TOTAL_CAP):
            raise ValueError("OUTPUT_CAP_OR_OVERWRITE")
        path = self.path(relative)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.created.add(relative)
        failure = Failure()
        try:
            view = memoryview(raw)
            while view:
                if clock is not None:
                    clock.check()
                wrote = os.write(fd, view)
                if wrote <= 0:
                    raise OSError("EVIDENCE_SHORT_WRITE")
                self.written_bytes += wrote
                view = view[wrote:]
            os.fsync(fd)
        except BaseException as error:
            failure.remember("evidence.write", error)
        finally:
            try:
                os.close(fd)
            except BaseException as error:
                failure.remember("evidence.close", error)
        failure.raise_first()
        actual = read_bytes(path, clock=clock)
        if actual != raw:
            raise ValueError("EVIDENCE_READBACK")
        identity = {"path": relative, "bytes": len(actual),
                    "sha256": hashlib.sha256(actual).hexdigest()}
        self.identities[relative] = identity
        if clock is not None:
            clock.check()
        return identity

    def preserve(self, relative, value, failure):
        try:
            return self.put(relative, value)
        except BaseException as error:
            failure.remember("preserve:" + relative, error)
            return None

    def verify(self, rows, clock):
        for row in rows:
            clock.check()
            path = self.root / row["path"]
            actual = read_bytes(path, clock=clock)
            if (len(actual) != row["bytes"]
                    or hashlib.sha256(actual).hexdigest() != row["sha256"]):
                raise ValueError("SEALED_ORIGINAL_CHANGED")
        clock.check()

    def inventory(self, clock=None):
        rows = []
        for path in sorted(self.root.rglob("*")):
            if clock is not None:
                clock.check()
            if path.is_symlink():
                raise ValueError("INVENTORY_SYMLINK")
            if path.is_dir():
                continue
            name = path.relative_to(self.root).as_posix()
            if name not in ALLOWED_FILES:
                raise ValueError("INVENTORY_UNDECLARED")
            raw = read_bytes(path, clock=clock)
            rows.append({"path": name, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
        if (len(rows) > SCIENCE_FILE_CAP
                or sum(row["bytes"] for row in rows) > SCIENCE_TOTAL_CAP):
            raise ValueError("INVENTORY_CAP")
        return rows
