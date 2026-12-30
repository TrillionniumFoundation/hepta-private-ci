"""Reassemble two exact transport parts without replacing an existing output.

This is an artifact verifier, not a project or scientific runner. It checks the
full part bytes, original ZIP identity and CRC/EOF for all 646 original members.
Usage: python REASSEMBLE_EVIDENCE.py PART_DIRECTORY NEW_OUTPUT_ZIP
"""
import hashlib
import os
from pathlib import Path
import sys
import zipfile

PARTS = (
    ("COMPLETE_AUDIT_EVIDENCE.zip.part00", 8162834,
     "b560c57ccca3793d1c8bca5e15fc15b288f75feed6b0079eb403e43d6c825580"),
    ("COMPLETE_AUDIT_EVIDENCE.zip.part01", 8162833,
     "28d2199c955280ee96c55bc5a99193259ab2766c87d5fc16019a6178baa4bcb0"),
)
TOTAL = 16325667
WHOLE = "37ea2b172e17585e8271669f446049e4142b4b9bb14cc8a26ce5c7b488bd55a3"


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder, target = Path(sys.argv[1]), Path(sys.argv[2])
    pieces = []
    for name, size, digest in PARTS:
        with (folder / name).open("rb") as stream:
            data = stream.read(size + 1)
            if len(data) != size or stream.read(1):
                raise ValueError("Part size/EOF: " + name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Part SHA256: " + name)
        pieces.append(data)
    original = b"".join(pieces)
    if len(original) != TOTAL or hashlib.sha256(original).hexdigest() != WHOLE:
        raise ValueError("Original ZIP identity")
    import io
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        members = archive.infolist()
        if len(members) != 646 or len({x.filename for x in members}) != 646:
            raise ValueError("Original member inventory")
        for member in members:
            with archive.open(member) as stream:
                count = 0
                while True:
                    chunk = stream.read(1 << 20)
                    if not chunk:
                        break
                    count += len(chunk)
                if count != member.file_size:
                    raise ValueError("Member length: " + member.filename)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as output:
            output.write(original)
            output.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    with target.open("rb") as output:
        readback = output.read(TOTAL + 1)
        if len(readback) != TOTAL or output.read(1):
            raise ValueError("Output length/EOF")
    if hashlib.sha256(readback).hexdigest() != WHOLE:
        raise ValueError("Output whole SHA256")
    print("Exact original ZIP written: 16325667 bytes; 646 members verified")


if __name__ == "__main__":
    main()
