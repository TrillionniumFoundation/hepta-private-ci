"""Stdlib identities and create-only I/O for the frozen rank-eight wrapper."""
import hashlib
import json
import os
from pathlib import Path
import re

FILE_CAP = 4 * 1024**2
SOURCE_COUNT, SOURCE_BYTES = 42, 310001
FREEZE_SHA = "e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4"
INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
ENTRY = "research/ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101/run_rank8.py"
INPUT_NAMES = {"INPUT_MANIFEST.json", "image.pt", "image.config.json", "speech.pt", "speech.config.json",
    *("image."+s+".u8" for s in ("train","validation","test")),
    *("speech."+s+".s16le" for s in ("train","validation","test")),
    *("speech."+s+".valid.u32le" for s in ("train","validation","test"))}


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def decode(raw):
    def pairs(items):
        result = {}
        for k,v in items:
            if k in result:
                raise ValueError("duplicate JSON field")
            result[k] = v
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))


def regular(path, expected=None, cap=FILE_CAP, empty=False):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink file required: "+str(path))
    before = path.stat()
    if not (0 if empty else 1) <= before.st_size <= cap:
        raise ValueError("bounded exact file: "+str(path))
    raw = path.read_bytes()
    after = path.stat()
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k)
            for k in ("st_dev","st_ino","st_size","st_mtime_ns")):
        raise ValueError("file changed during read: "+str(path))
    if expected is not None and identity(raw) != expected:
        raise ValueError("pinned file identity differs: "+str(path))
    return raw


def write_once(path, raw):
    path = Path(path)
    if type(raw) is not bytes or len(raw) > FILE_CAP:
        raise ValueError("bounded create-only document")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short create-only write")
        stream.flush(); os.fsync(stream.fileno())
    if regular(path,empty=True) != raw:
        raise ValueError("create-only readback differs")
    return identity(raw)


def document(path, value):
    return write_once(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def relative(name):
    p = Path(name)
    if (type(name) is not str or not name or p.is_absolute() or ".." in p.parts
            or str(p) != name or name in (".","..") or "\x00" in name):
        raise ValueError("canonical relative member")
    return p


def source_expected(raw):
    if identity(raw) != {"bytes":11465,"sha256":FREEZE_SHA}:
        raise ValueError("exact rank-eight source-freeze bytes")
    frozen = decode(raw)
    if (frozen["schema"] != "hepta.speech-speakerfold-rank8-source.v1"
            or len(frozen["files"]) != SOURCE_COUNT or frozen["entry"] != ENTRY
            or sum(r["bytes"] for r in frozen["files"]) != SOURCE_BYTES
            or (frozen["scientific_seconds"],frozen["tree_seconds"],frozen["external_seconds"]) != (450,540,600)
            or frozen["automatic_scientific_retry"] is not False):
        raise ValueError("fixed 42-source and timing contract")
    result = {"SOURCE_FREEZE.json":identity(raw)}
    for row in frozen["files"]:
        name = "science_repo/"+str(relative(row["path"]))
        if name in result or type(row["bytes"]) is not int or not 0 < row["bytes"] <= FILE_CAP:
            raise ValueError("unique bounded frozen source path field")
        if type(row["sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}",row["sha256"]):
            raise ValueError("source SHA256")
        result[name] = {k:row[k] for k in ("bytes","sha256")}
    return frozen,result

