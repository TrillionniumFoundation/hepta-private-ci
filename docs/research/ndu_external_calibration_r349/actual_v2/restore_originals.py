"""Restore exact original members; performs no experiment or source import."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: restore_originals.py envelope.json NEW_OUTPUT_DIR")
    envelope = json.loads(Path(sys.argv[1]).read_bytes())
    raw = envelope["original_utf8"].encode("utf-8")
    if len(raw) != envelope["bytes"] or digest(raw) != envelope["sha256"]:
        raise ValueError("complete original identity")
    packet = json.loads(raw)
    restored = []
    names = set()
    total = 0
    for member in packet["members"]:
        name = member["name"]
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or name in names:
            raise ValueError("unsafe or duplicate member")
        names.add(name)
        size = member["bytes"]
        if type(size) is not int or not 0 <= size <= 8 * 1024 * 1024:
            raise ValueError("bounded original size")
        encoding = member["encoding"]
        if encoding == "utf-8":
            data = member["content"].encode("utf-8")
        elif encoding in ("base64", "gzip-base64"):
            data = base64.b64decode(member["content"], validate=True)
            if encoding == "gzip-base64":
                compressed = member["compressed_identity"]
                if len(data) != compressed["bytes"] or digest(data) != compressed["sha256"]:
                    raise ValueError("compressed identity")
                with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
                    data = stream.read(size + 1)
        else:
            raise ValueError("unsupported encoding")
        if len(data) != size or digest(data) != member["sha256"]:
            raise ValueError("decoded original identity: " + name)
        total += size
        if total > 32 * 1024 * 1024:
            raise ValueError("bounded total original bytes")
        restored.append((path, data))
    if len(restored) != packet["member_count"]:
        raise ValueError("complete member count")
    output = Path(sys.argv[2])
    output.mkdir(parents=False, exist_ok=False)
    for relative, data in restored:
        target = output.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    print(json.dumps({"restored_members": len(restored), "original_bytes": total,
                      "scientific_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    main()
