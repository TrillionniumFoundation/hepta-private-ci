#!/usr/bin/env python3
"""Verify a historical ZIP and its single source member; never extracts or runs it."""
from pathlib import Path
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parent
ARCHIVE_SHA = "fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113"
ARCHIVE_BLOB = "5dc74c257849ab7955783ea0f50e7c92ca081807"
SOURCE_SHA = "701577d4b2c9bed77c6112132d1ddfbe99dfe38ed78d47bf601230af495671d8"
MEMBER = "tools/hcsn/qvi_sensitivity_20261221/training_common.rs"
def main():
    if not __debug__:
        raise RuntimeError("optimized Python not allowed")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    path = parser.parse_args().archive
    if path.stat().st_size != 850524:
        raise ValueError("archive size mismatch")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if digest != ARCHIVE_SHA or blob != ARCHIVE_BLOB:
        raise ValueError("original archive identity mismatch")
    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist().count(MEMBER) != 1:
            raise ValueError("source member absent or ambiguous")
        if archive.getinfo(MEMBER).file_size != 5014:
            raise ValueError("source member size mismatch")
        data = archive.read(MEMBER)
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA:
        raise ValueError("source identity mismatch")
    if data != (ROOT/"payload"/MEMBER).read_bytes():
        raise ValueError("payload differs from historical source")
    print(json.dumps({
        "schema":"hepta.hcsn.original-source.byte-verification.v1",
        "passed":True,"archive_path":str(path),"archive_bytes":len(raw),
        "archive_sha256":digest,"archive_git_blob":blob,
        "member":MEMBER,"member_bytes":len(data),"member_sha256":SOURCE_SHA,
        "payload_identical":True,"model_solver_compiler_runs":0,
    },indent=2))
if __name__ == "__main__":
    main()
