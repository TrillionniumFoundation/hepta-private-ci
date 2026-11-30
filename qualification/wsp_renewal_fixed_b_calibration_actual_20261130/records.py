"""Create-only records and bounded append frames for one no-spawn science job."""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import zipfile

MAGIC = b"HBFQ1\r\n\x00"
CAP = 32 << 20
RESERVE = 1 << 20
FINAL_RESERVE = 2 << 20
FRAME_CAP = 8 << 20


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parsed(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Records:
    def __init__(self, root, np):
        self.root, self.np = Path(root), np
        self.frames, self.identities, self.blocked = [], {}, False
        self.scope, self.phase_costs = {}, {}

    def room(self, extra, reserve=True):
        total = sum(p.stat().st_size for p in self.root.iterdir() if p.is_file())
        if total + extra > CAP - (FINAL_RESERVE if reserve else 0):
            raise OverflowError("fixed total science-output cap, with final metadata reserve")

    def put(self, name, value, final=False):
        if Path(name).name != name:
            raise ValueError("flat owned record name")
        raw = encoded(value)
        if len(raw) > RESERVE:
            raise OverflowError("bounded JSON record")
        self.room(len(raw), not final)
        path = self.root / name
        with path.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        sync_directory(self.root)
        if path.read_bytes() != raw:
            raise ValueError("record whole-byte readback")
        return dict(bytes=len(raw), sha256=sha(raw))

    def event(self, stage, detail):
        raw = encoded(dict(stage=stage, scope=self.scope, detail=detail))
        self.room(len(raw))
        path = self.root / "PROGRESS.jsonl"
        first = not path.exists()
        with path.open("ab") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        if first:
            sync_directory(self.root)

    def frame(self, fit, stage, metadata, arrays):
        if self.blocked:
            raise RuntimeError("prior frame write not acknowledged; no append retry")
        if type(fit) is not int or fit not in (11, 23, 37, 53, 71):
            raise ValueError("fixed parent identity")
        if "_record" in arrays or any(not isinstance(x, self.np.ndarray) or x.dtype.hasobject for x in arrays.values()):
            raise ValueError("nonobject array payload")
        buffer = io.BytesIO()
        record = dict(fit=fit, stage=stage, metadata=metadata,
            arrays={name: dict(shape=list(value.shape), dtype=value.dtype.str, bytes=value.nbytes,
                sha256=sha(value.tobytes(order="C"))) for name, value in arrays.items()})
        self.np.savez_compressed(buffer, _record=self.np.frombuffer(encoded(record), dtype="u1"), **arrays)
        raw = buffer.getvalue()
        if len(raw) > FRAME_CAP:
            raise OverflowError("one complete frame exceeds frozen cap")
        name = "FIT_" + str(fit) + ".frames"
        path = self.root / name
        packet = struct.pack(">Q", len(raw)) + bytes.fromhex(sha(raw)) + raw
        self.room(len(packet) + (0 if name in self.identities else len(MAGIC)))
        self.blocked = True
        if name not in self.identities:
            with path.open("xb") as stream:
                stream.write(MAGIC); stream.flush(); os.fsync(stream.fileno())
                stat = os.fstat(stream.fileno()); self.identities[name] = (stat.st_dev, stat.st_ino)
            sync_directory(self.root)
        with path.open("r+b") as stream:
            stat = os.fstat(stream.fileno())
            if (stat.st_dev, stat.st_ino) != self.identities[name]:
                raise ValueError("owned frame file identity changed")
            stream.seek(0, os.SEEK_END); offset = stream.tell()
            if stream.write(packet) != len(packet):
                raise IOError("partial frame write")
            stream.flush(); os.fsync(stream.fileno())
            stream.seek(offset)
            if stream.read(len(packet)) != packet:
                raise ValueError("actual appended bytes differ")
        item = dict(path=name, offset=offset, payload_bytes=len(raw), payload_sha256=sha(raw),
                    fit=fit, stage=stage)
        self.frames.append(item)
        self.blocked = False
        self.event("FRAME_DURABLE", item)
        return item, self.decode(raw)

    def decode(self, raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            if (len(names) != len(set(names)) or sum(x.file_size for x in archive.infolist()) > 16 << 20
                    or archive.testzip() is not None):
                raise ValueError("bounded complete frame archive")
        with self.np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            record = parsed(archive["_record"].tobytes())
            arrays = {name: archive[name] for name in archive.files if name != "_record"}
        observed = {name: dict(shape=list(value.shape), dtype=value.dtype.str, bytes=value.nbytes,
            sha256=sha(value.tobytes(order="C"))) for name, value in arrays.items()}
        if observed != record["arrays"]:
            raise ValueError("complete decoded array-word identity")
        return record, arrays

    def finish(self):
        if self.blocked:
            raise RuntimeError("unknown frame tail")
        for name, identity in self.identities.items():
            expected = [f for f in self.frames if f["path"] == name]
            path = self.root / name
            with path.open("rb") as stream:
                stat = os.fstat(stream.fileno())
                if (stat.st_dev, stat.st_ino) != identity or stream.read(len(MAGIC)) != MAGIC:
                    raise ValueError("frame identity/header changed")
                for item in expected:
                    if stream.tell() != item["offset"]:
                        raise ValueError("frame position")
                    header = stream.read(40)
                    if len(header) != 40 or struct.unpack(">Q", header[:8])[0] != item["payload_bytes"]:
                        raise ValueError("frame length")
                    raw = stream.read(item["payload_bytes"])
                    if sha(raw) != item["payload_sha256"] or header[8:].hex() != item["payload_sha256"]:
                        raise ValueError("frame whole payload")
                    self.decode(raw)
                if stream.read(1):
                    raise ValueError("uncommitted frame tail")
        return self.put("FRAME_INDEX.json", dict(schema="hepta-fixed-b-calibration-frames-v1", frames=self.frames), final=True)
