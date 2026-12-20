"""Receive already-produced files; never import or execute scientific code."""

import base64
import hashlib
import json
import sys
from pathlib import Path


BASE = Path(__file__).resolve().parent
REMOTE = "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1/run_01/"
EXPECTED = json.loads((BASE / "actual_carrier/COLLECTION.json").read_bytes())["files"]
OUT = BASE / "actual_run_01"
CHUNKS = BASE / "readback_chunks"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put_exact(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.is_file() and not path.is_symlink()
        assert path.read_bytes() == data, str(path)
    else:
        with path.open("xb") as stream:
            stream.write(data)


def status():
    files = []
    pending = []
    for name, pin in EXPECTED.items():
        path = OUT / name
        if path.exists():
            data = path.read_bytes()
            assert len(data) == pin["bytes"] and digest(data) == pin["sha256"], name
            files.append({"name": name, **pin})
            continue
        directory = CHUNKS / name
        receipts = sorted(directory.glob("*.json")) if directory.exists() else []
        seen = {}
        version = None
        for receipt in receipts:
            item = json.loads(receipt.read_bytes())
            if version is None:
                version = item["version"]
            assert item["version"] == version
            seen[item["offset"]] = item
        missing = [offset for offset in range(0, pin["bytes"], 65536) if offset not in seen]
        pending.append({"name": name, **pin, "version": version, "missing_offsets": missing})
    return {"complete_files": len(files), "complete_bytes": sum(x["bytes"] for x in files),
            "expected_files": len(EXPECTED), "files": files, "pending": pending}


if len(sys.argv) == 1:
    print(json.dumps(status(), ensure_ascii=False))
else:
    item = json.loads(sys.argv[1])
    assert item["path"].startswith(REMOTE)
    name = item["path"][len(REMOTE):]
    assert name in EXPECTED and ".." not in Path(name).parts
    pin = EXPECTED[name]
    assert item["size"] == pin["bytes"]
    offset = item["offset"]
    assert isinstance(offset, int) and offset >= 0 and offset % 65536 == 0
    data = base64.b64decode(item["data_base64"], validate=True)
    assert 0 < len(data) <= 65536
    assert digest(data) == item["chunk_sha256"]
    assert item["next_offset"] == offset + len(data) <= item["size"]
    assert item["eof"] == (item["next_offset"] == item["size"])
    if not item["eof"]:
        assert len(data) == 65536
    directory = CHUNKS / name
    meta = {key: value for key, value in item.items() if key != "data_base64"}
    prior = directory / "000000000.json"
    if offset:
        assert prior.is_file(), "first version must be pinned before later chunks"
        assert json.loads(prior.read_bytes())["version"] == item["version"]
    put_exact(directory / (f"{offset:09d}.bin"), data)
    put_exact(directory / (f"{offset:09d}.json"), (json.dumps(meta, sort_keys=True) + "\n").encode())
    offsets = range(0, pin["bytes"], 65536)
    complete = all((directory / (f"{part:09d}.bin")).is_file() for part in offsets)
    if complete:
        whole = b"".join((directory / (f"{part:09d}.bin")).read_bytes() for part in offsets)
        assert len(whole) == pin["bytes"] and digest(whole) == pin["sha256"], name
        put_exact(OUT / name, whole)
    print(json.dumps({"name": name, "offset": offset, "next_offset": item["next_offset"],
                      "version": item["version"], "chunk_verified": True,
                      "whole_file_verified": complete}))
