"""Receive exact collected bytes; this does not execute the benchmark."""
import base64
import hashlib
import json
from pathlib import Path
import sys

def digest(b):
    return hashlib.sha256(b).hexdigest()

def main():
    payload_path = Path(sys.argv[1])
    destination = Path(sys.argv[2])
    payload = json.loads(payload_path.read_bytes())
    expected = {r["path"]: r for r in payload["expected"]["files"]}
    expected.update({r["path"]: dict(r, name=k+".log") for k, r in payload["expected"]["logs"].items()})
    destination.mkdir(parents=True, exist_ok=False)
    records, seen = [], set()
    def save(path, content):
        wanted = expected[path]
        name = wanted["name"]
        if Path(name).name != name or name in seen:
            raise ValueError("output name")
        if len(content) != wanted["bytes"] or digest(content) != wanted["sha256"]:
            raise ValueError("actual output identity: "+name)
        seen.add(name)
        with (destination/name).open("xb") as f:
            f.write(content)
        records.append(dict(path=name, bytes=len(content), sha256=digest(content)))
    for record in payload["texts"]["files"]:
        if not record["eof"] or record["path"] not in expected:
            raise ValueError("text extent")
        raw = record["text"].encode("utf-8")
        if record["size"] != len(raw) or record["sha256"] != digest(raw):
            raise ValueError("text read identity")
        save(record["path"], raw)
    info, parts, offset = payload["zip_info"], [], 0
    chunk_receipts = []
    for chunk in payload["chunks"]:
        if chunk["path"] != info["path"] or chunk["version"] != info["version"] or chunk["size"] != info["size"]:
            raise ValueError("chunk immutable binding")
        raw = base64.b64decode(chunk["data_base64"], validate=True)
        if chunk["offset"] != offset or chunk["next_offset"] != offset+len(raw) or digest(raw) != chunk["chunk_sha256"]:
            raise ValueError("chunk continuity/hash")
        offset += len(raw)
        if chunk["eof"] != (offset == info["size"]):
            raise ValueError("chunk eof")
        parts.append(raw)
        chunk_receipts.append({k:v for k,v in chunk.items() if k != "data_base64"})
    raw = b"".join(parts)
    if len(raw) != info["size"] or digest(raw) != info["sha256"]:
        raise ValueError("whole immutable file")
    save(info["path"], raw)
    if len(seen) != 6 or seen != {x["name"] for x in expected.values()}:
        raise ValueError("incomplete declared output set")
    receipt = dict(schema="r18-gate-exact-local-receive-v1",
                   original_outputs=payload["expected"], zip_file_info=info,
                   chunk_receipts=chunk_receipts, files=sorted(records,key=lambda r:r["path"]),
                   byte_exact=True, benchmark_reexecuted=False)
    with (destination/"RECEIVE.json").open("x") as f:
        json.dump(receipt,f,indent=2,sort_keys=True); f.write("\n")
    print(json.dumps(dict(files=len(records),total_bytes=sum(r["bytes"] for r in records),
                         zip_sha256=info["sha256"],all_original_sha256_match=True)))

if __name__ == "__main__":
    main()
