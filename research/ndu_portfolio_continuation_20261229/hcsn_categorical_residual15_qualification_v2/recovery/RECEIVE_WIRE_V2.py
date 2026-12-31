"""Bounded LF-only data receiver; no science, array, fixture or numerical imports."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

START = time.monotonic()
EXPIRED = False
WIRE_CAP = 196608
ARCHIVE_CAP = 131072
FILE_CAP = 2097152
TOTAL_CAP = 20971520


class Failure:
    def __init__(self):
        self.primary = self.tb = None
        self.secondary = []

    def remember(self, error):
        if self.primary is None:
            self.primary, self.tb = error, error.__traceback__
        else:
            try:
                if len(self.secondary) < 32:
                    self.secondary.append(type(error).__name__)
                self.primary.add_note("secondary: " + type(error).__name__)
            except BaseException:
                pass

    def attempt(self, fn):
        try:
            return fn()
        except BaseException as error:
            self.remember(error)
            return None

    def raise_first(self):
        if self.primary is not None:
            raise self.primary.with_traceback(self.tb)


def alarm(*unused):
    global EXPIRED
    EXPIRED = True
    raise TimeoutError("WIRE_READBACK_TWENTY_SECONDS")


def require(value, code):
    if not value:
        raise ValueError(code)


def clock():
    require(not EXPIRED and time.monotonic() - START < 20, "RECEIVER_DEADLINE")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def bounded_file(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    failure = Failure()
    raw = None
    try:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= limit, "BOUNDED_REGULAR_INPUT")
        parts, total = [], 0
        while True:
            clock()
            chunk = os.read(fd, min(65536, limit + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            require(total <= limit, "INPUT_READ_CAP")
            parts.append(chunk)
        raw = b"".join(parts)
        require(len(raw) == st.st_size, "INPUT_SIZE_STABLE")
    except BaseException as error:
        failure.remember(error)
    finally:
        failure.attempt(lambda: os.close(fd))
    failure.raise_first()
    return raw


def write_new(path, raw, limit=FILE_CAP):
    require(type(raw) is bytes and len(raw) <= limit, "OUTPUT_SIZE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    failure = Failure()
    try:
        remaining = memoryview(raw)
        while remaining:
            clock()
            n = os.write(fd, remaining)
            require(n > 0, "SHORT_OUTPUT_WRITE")
            remaining = remaining[n:]
        os.fsync(fd)
    except BaseException as error:
        failure.remember(error)
    finally:
        failure.attempt(lambda: os.close(fd))
    failure.raise_first()
    require(bounded_file(path, limit) == raw, "OUTPUT_EXACT_READBACK")


def member_bytes(archive, info):
    require(0 <= info.file_size <= FILE_CAP, "ZIP_FILE_CAP")
    stream = archive.open(info, "r")
    failure = Failure()
    result = None
    try:
        parts, total = [], 0
        while True:
            clock()
            chunk = stream.read(min(65536, info.file_size + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            require(total <= info.file_size, "ZIP_DECLARED_SIZE_CAP")
            parts.append(chunk)
        require(total == info.file_size, "ZIP_EXACT_DECLARED_SIZE")
        result = b"".join(parts)
    except BaseException as error:
        failure.remember(error)
    finally:
        failure.attempt(stream.close)
    failure.raise_first()
    return result


def unpack_originals(archive_bytes, receipt):
    payload = {}
    archive = zipfile.ZipFile(io.BytesIO(archive_bytes), "r")
    failure = Failure()
    try:
        infos = archive.infolist()
        require(len(infos) == receipt["members"] <= 1030
                and len({i.filename for i in infos}) == len(infos), "ZIP_MEMBER_COUNT")
        require(sum(i.file_size for i in infos) == receipt["member_bytes"] <= TOTAL_CAP,
                "ZIP_TOTAL_CAP")
        for info in infos:
            name = info.filename
            require(name.isascii() and 0 < len(name) <= 240 and "\\" not in name
                    and not name.startswith("/") and not info.is_dir()
                    and all(p not in ("", ".", "..") for p in name.split("/"))
                    and info.compress_type == zipfile.ZIP_DEFLATED,
                    "ZIP_SAFE_MEMBER")
            payload[name] = member_bytes(archive, info)
        # Reading every member through EOF has already validated every stored CRC.
    except BaseException as error:
        failure.remember(error)
    finally:
        failure.attempt(archive.close)
    failure.raise_first()
    return payload


def decode_frame(raw):
    require(0 < len(raw) <= WIRE_CAP and raw.endswith(b"\n")
            and all(c not in raw for c in (b"\r", b"\v", b"\f")),
            "STRICT_COMPLETE_LF_WIRE")
    raw.decode("ascii")
    lines = raw[:-1].split(b"\n")
    require(len(lines) >= 3 and lines[0].startswith(b"RESIDUAL15_BEGIN ")
            and lines[-1].startswith(b"RESIDUAL15_END "), "ONE_COMPLETE_FRAME")
    begin = json.loads(lines[0][len(b"RESIDUAL15_BEGIN "):])
    end = json.loads(lines[-1][len(b"RESIDUAL15_END "):])
    count = begin["chunks"]
    require(begin["schema"] == "hepta.residual15.archive-wire.v1"
            and type(count) is int and 0 < count <= 44
            and len(lines) == count + 2, "WIRE_SCHEMA_AND_COUNT")
    parts = []
    for i, line in enumerate(lines[1:-1]):
        prefix = ("RESIDUAL15_DATA " + str(i) + " ").encode("ascii")
        require(line.startswith(prefix), "EXACT_CHUNK_ORDER")
        part = line[len(prefix):]
        require(0 < len(part) <= 4096, "CHUNK_WIDTH")
        parts.append(part)
    encoded = b"".join(parts)
    data = base64.b64decode(encoded, validate=True)
    require(base64.b64encode(data) == encoded, "CANONICAL_ARCHIVE_BASE64")
    require(pin(data) == begin["archive"] == end["archive"]
            and end["chunks"] == count and len(data) <= ARCHIVE_CAP, "ARCHIVE_IDENTITY")
    receipt_encoded = begin["receipt_base64"].encode("ascii")
    receipt_raw = base64.b64decode(receipt_encoded, validate=True)
    require(len(receipt_raw) <= 65536 and base64.b64encode(receipt_raw) == receipt_encoded,
            "BOUNDED_CANONICAL_RECEIPT")
    require(pin(receipt_raw) == {k: begin["receipt"][k] for k in ("bytes", "sha256")},
            "RECEIPT_RAW_IDENTITY")
    receipt = json.loads(receipt_raw)
    require({k: receipt["archive"][k] for k in ("bytes", "sha256")} == pin(data),
            "RECEIPT_ARCHIVE_BINDING")
    return data, receipt_raw, receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wire", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    failure = Failure()
    output = None
    try:
        raw = bounded_file(Path(args.wire), WIRE_CAP)
        data, receipt_raw, receipt = decode_frame(raw)
        payload = unpack_originals(data, receipt)
        manifest = json.loads(payload["capture/ARCHIVE_MANIFEST_V1.json"])
        names = {row["path"] for row in manifest["originals"]}
        require(len(names) == len(manifest["originals"]), "ORIGINAL_DUPLICATES")
        for row in manifest["originals"]:
            require(pin(payload[row["path"]]) == {k: row[k] for k in ("bytes", "sha256")},
                    "ORIGINAL_SHA256")
        require(set(payload) == names | {"capture/ARCHIVE_MANIFEST_V1.json",
                "capture/STATIC_SOURCE_IDENTITIES_V1.json", "capture/SOURCE_FREEZE_V3.json"},
                "EXACT_MANIFEST_MEMBER_SET")
        require(manifest["cohort"] == 2 and manifest["prior_observed_scientific_executions"] == 1
                and manifest["maximum_scientific_executions_all_routes"] == 2, "COHORT_HISTORY")
        target = Path(args.output)
        for parent in target.parents:
            require(not parent.is_symlink(), "OUTPUT_PARENT_SYMLINK")
        target.mkdir(mode=0o700, exist_ok=False)
        output = target
        write_new(output / "RESIDUAL15_COHORT2_COMPLETE_ORIGINALS_V1.zip", data, ARCHIVE_CAP)
        write_new(output / "ARCHIVE_RECEIPT_V1.json", receipt_raw, 65536)
        write_new(output / "ORIGINAL_TOOL_WIRE.txt", raw, WIRE_CAP)
        for name, member in payload.items():
            path = output / "originals" / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_new(path, member)
        summary = {"schema": "hepta.residual15.wire-readback.v2", "passed": True,
                   "archive": pin(data), "wire": pin(raw), "receipt": pin(receipt_raw),
                   "members": len(payload), "all_crc_and_original_sha256_verified": True,
                   "inner_launcher_exit_code": receipt["inner_launcher_exit_code"],
                   "cohort": 2, "new_scientific_calls": 0, "array_deserializations": 0,
                   "elapsed_seconds": time.monotonic() - START,
                   "authority_also_requires_zero_reader_tool_exit": True}
        write_new(output / "WIRE_READBACK_V2.json", json_bytes(summary), 65536)
        print(json.dumps(summary, sort_keys=True), flush=True)
        clock()
    except BaseException as error:
        failure.remember(error)
    finally:
        failure.attempt(lambda: signal.setitimer(signal.ITIMER_REAL, 0))
        failure.attempt(clock)
    if failure.primary is not None and output is not None:
        failure.attempt(lambda: write_new(output / "RECEIVER_FAILURE_V2.json", json_bytes({
            "primary_type": type(failure.primary).__name__,
            "secondary_types": failure.secondary, "scientific_retries": 0}), 65536))
    failure.raise_first()
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    os.sched_setaffinity(0, {0})
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 20)
    raise SystemExit(main())
