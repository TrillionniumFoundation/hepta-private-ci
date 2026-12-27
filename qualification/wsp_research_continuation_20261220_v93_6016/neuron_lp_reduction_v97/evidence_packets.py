"""SOURCE_ONLY bounded evidence packets; no target/numerical imports.

Twenty-eight fixed parts retain a self-describing byte stream, including any partial
last frame. A frame can cross a part boundary. No compression or data selection.
"""
import hashlib
import json
import os
import stat
import struct

MAGIC = b"HTAPF002"
HEADER = struct.Struct("<8sIIQ32s8s")
PART_BYTES = 3932160
PART_COUNT = 28
MAX_OBJECTS = 4608
MAX_NAME = 120
MAX_LOGICAL_FILE = 2 << 20
MAX_LOGICAL_TOTAL = 24 << 20
MAX_STREAM = MAX_LOGICAL_TOTAL + MAX_OBJECTS*(HEADER.size+MAX_NAME)
MAX_CONTROL_FILE = 2 << 20
PART_NAMES = tuple("EVIDENCE_PART_%02d.bin" % i for i in range(PART_COUNT))
ARTIFACT_NAMES = PART_NAMES + ("EVIDENCE_INDEX.json", "RESULT.json")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False)+"\n").encode("utf-8")

def file_identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

class PacketSink:
    def __init__(self, directory, checkpoint):
        self.directory = os.path.abspath(directory)
        require(os.path.isdir(self.directory) and not os.path.islink(self.directory),
                "caller supplies a private output directory")
        self.checkpoint = checkpoint
        self.records, self.names, self.parts = [], set(), []
        self.poisoned = False
        self.closed = False
        self.current = 0
        self.logical_declared = self.logical_written = self.stream_bytes = 0
        self.whole_hash = hashlib.sha256()
        self.io_errors = []
        self.readback_bytes = 0
        try:
            for name in PART_NAMES:
                path = os.path.join(self.directory, name)
                fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
                st = os.fstat(fd)
                self.parts.append({"name":name, "path":path, "fd":fd,
                                   "dev":st.st_dev, "ino":st.st_ino,
                                   "bytes":0, "hash":hashlib.sha256(),
                                   "fsync_succeeded":False})
                require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == 0,
                        "new regular private part")
        except BaseException as exc:
            self.poisoned = True
            self.io_errors.append({"phase":"part_create","error":type(exc).__name__})
            for part in self.parts:
                if part["fd"] is not None:
                    try:
                        os.close(part["fd"])
                    finally:
                        part["fd"] = None
            raise

    def _close_part(self, part):
        fd = part["fd"]
        if fd is None:
            return
        error = None
        try:
            os.fsync(fd)
            part["fsync_succeeded"] = True
        except BaseException as exc:
            self.poisoned = True
            self.io_errors.append({"phase":"part_fsync","name":part["name"],
                                   "error":type(exc).__name__})
            error = exc
        try:
            os.close(fd)
        except BaseException as exc:
            self.poisoned = True
            self.io_errors.append({"phase":"part_close","name":part["name"],
                                   "error":type(exc).__name__})
            if error is None:
                error = exc
        finally:
            part["fd"] = None
        if error is not None:
            raise error

    def _write(self, data, *, payload):
        view = memoryview(data)
        offset = 0
        while offset < len(view):
            self.checkpoint("packet_write", self.stream_bytes)
            require(self.current < PART_COUNT, "fixed eight part capacity")
            part = self.parts[self.current]
            if part["bytes"] == PART_BYTES:
                self._close_part(part)
                self.current += 1
                continue
            take = min(65536, len(view)-offset, PART_BYTES-part["bytes"])
            require(self.stream_bytes+take <= MAX_STREAM, "fixed complete stream bound")
            try:
                n = os.write(part["fd"], view[offset:offset+take])
                require(type(n) is int and 0 < n <= take, "positive bounded write")
            except BaseException as exc:
                self.poisoned = True
                self.io_errors.append({"phase":"part_write","name":part["name"],
                                       "error":type(exc).__name__})
                raise
            chunk = view[offset:offset+n]
            part["hash"].update(chunk)
            self.whole_hash.update(chunk)
            part["bytes"] += n
            self.stream_bytes += n
            if payload:
                self.logical_written += n
            offset += n

    def emit(self, name, obj):
        try:
            return self._emit(name, obj)
        except BaseException as exc:
            self.poisoned = True
            self.io_errors.append({"phase":"emit_failed","name":str(name)[:MAX_NAME],
                                   "error":type(exc).__name__})
            raise

    def _emit(self, name, obj):
        require(not self.poisoned and not self.closed, "packet sink is usable")
        require(type(name) is str and name.isascii() and 1 <= len(name) <= MAX_NAME
                and "/" not in name and "\\" not in name and name not in (".","..")
                and name not in self.names, "unique bounded flat logical name")
        body = encode(obj)
        require(len(body) <= MAX_LOGICAL_FILE, "one logical file cap")
        require(len(self.records) < MAX_OBJECTS
                and self.logical_declared+len(body) <= MAX_LOGICAL_TOTAL,
                "complete declared logical output cap")
        self.names.add(name)
        self.logical_declared += len(body)
        nb = name.encode("ascii")
        digest = hashlib.sha256(body).digest()
        ordinal = len(self.records)
        header = HEADER.pack(MAGIC, ordinal, len(nb), len(body), digest, b"\0"*8)
        start = self.stream_bytes
        record = {"ordinal":ordinal, "name":name, "offset":start,
                  "header_bytes":HEADER.size, "name_bytes":len(nb),
                  "bytes":len(body), "sha256":digest.hex(),
                  "frame_bytes_expected":len(header)+len(nb)+len(body),
                  "frame_bytes_written":0, "payload_bytes_written":0,
                  "completed":False}
        self.records.append(record)
        try:
            self._write(header, payload=False)
            self._write(nb, payload=False)
            self._write(body, payload=True)
            part = self.parts[self.current]
            os.fsync(part["fd"])
            part["fsync_succeeded"] = True
            record["completed"] = True
        finally:
            record["frame_bytes_written"] = self.stream_bytes-start
            record["payload_bytes_written"] = max(0, min(
                len(body), record["frame_bytes_written"]-len(header)-len(nb)))

    def finish_parts(self):
        require(not self.closed, "part finalization is unique")
        self.closed = True
        for part in self.parts:
            try:
                self._close_part(part)
            except BaseException:
                pass
        observed = []
        whole = hashlib.sha256()
        for part in self.parts:
            fd = None
            try:
                fd = os.open(part["path"], os.O_RDONLY|os.O_NOFOLLOW)
                before = os.fstat(fd)
                require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                        and (before.st_dev,before.st_ino)==(part["dev"],part["ino"])
                        and before.st_size == part["bytes"] <= PART_BYTES,
                        "same retained bounded part")
                h = hashlib.sha256()
                total = 0
                while True:
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    self.readback_bytes += len(chunk)
                    h.update(chunk);whole.update(chunk)
                require(total == part["bytes"]
                        and h.hexdigest() == part["hash"].hexdigest()
                        and file_identity(before) == file_identity(os.fstat(fd)),
                        "whole retained part bytes")
                observed.append({"name":part["name"],"bytes":total,
                                 "sha256":h.hexdigest(),"readback_complete":True,
                                 "fsync_succeeded":part["fsync_succeeded"]})
            except BaseException as exc:
                self.poisoned = True
                self.io_errors.append({"phase":"part_readback","name":part["name"],
                                       "error":type(exc).__name__})
                observed.append({"name":part["name"],"bytes_written":part["bytes"],
                                 "sha256_written_prefix":part["hash"].hexdigest(),
                                 "readback_complete":False,
                                 "error":type(exc).__name__})
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except BaseException as exc:
                        self.poisoned = True
                        self.io_errors.append({"phase":"readback_close","name":part["name"],
                                               "error":type(exc).__name__})
        full_readback = (len(observed)==PART_COUNT
                         and all(x["readback_complete"] for x in observed)
                         and self.readback_bytes == self.stream_bytes
                         and whole.hexdigest() == self.whole_hash.hexdigest())
        if not full_readback:
            self.poisoned = True
        return {
            "schema":"fixed-28-part-self-describing-frames-v85",
            "frame_magic_ascii":MAGIC.decode("ascii"),
            "header_struct":"<8sIIQ32s8s",
            "header_bytes":HEADER.size,
            "reserved_header_bytes_are_zero":True,
            "record_name_encoding":"ASCII",
            "record_payload_encoding":"sorted indent2 ensure_ascii JSON plus newline",
            "part_capacity_bytes":PART_BYTES, "part_count":PART_COUNT,
            "empty_unused_parts_retained":True,
            "frames_may_cross_part_boundaries":True,
            "parts":observed, "records":self.records,
            "record_attempts":len(self.records),
            "completed_records":sum(int(x["completed"]) for x in self.records),
            "logical_declared_bytes":self.logical_declared,
            "logical_payload_actual_prefix_bytes":self.logical_written,
            "stream_actual_prefix_bytes":self.stream_bytes,
            "stream_actual_prefix_sha256":self.whole_hash.hexdigest(),
            "all_part_prefix_bytes_read_back":full_readback,
            "readback_bytes":self.readback_bytes,
            "poisoned":self.poisoned, "io_errors":self.io_errors,
            "limits":{"objects":MAX_OBJECTS,"name_bytes":MAX_NAME,
                      "logical_file_bytes":MAX_LOGICAL_FILE,
                      "logical_total_bytes":MAX_LOGICAL_TOTAL,
                      "stream_bytes":MAX_STREAM,
                      "part_bytes":PART_BYTES,
                      "control_file_bytes":MAX_CONTROL_FILE},
        }

def write_control(directory, name, obj):
    """Separate terminal reserve; never hides packet poison or retries a write."""
    require(name in ("EVIDENCE_INDEX.json","RESULT.json"), "fixed control name")
    body = encode(obj)
    require(len(body) <= MAX_CONTROL_FILE, "terminal control file cap")
    require(name != "RESULT.json" or len(body) <= 131072, "small result control reserve")
    path = os.path.join(os.path.abspath(directory), name)
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    written = 0
    try:
        while written < len(body):
            n = os.write(fd, body[written:written+65536])
            require(type(n) is int and 0 < n <= min(65536,len(body)-written),
                    "positive terminal write")
            written += n
        os.fsync(fd)
    finally:
        os.close(fd)
    check = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st = os.fstat(check)
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == len(body),
                "whole terminal extent")
        chunks = []
        while True:
            chunk = os.read(check,65536)
            if not chunk:
                break
            chunks.append(chunk)
        require(b"".join(chunks)==body and file_identity(st)==file_identity(os.fstat(check)),
                "terminal whole byte readback")
    finally:
        os.close(check)
    return {"name":name,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
