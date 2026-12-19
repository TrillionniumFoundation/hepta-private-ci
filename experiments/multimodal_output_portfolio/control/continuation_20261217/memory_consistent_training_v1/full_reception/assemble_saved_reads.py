"""Pure saved-byte reception assembly. No archived source imports or execution."""
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path("/tmp/hepta_ndu_20261217")
HANDOFF = ROOT/"MEMORY18_RECEPTION_HANDOFF.json"
CHUNKS = ROOT/"memory_route_validation_chunks"
OUT = ROOT/"memory_route_validation_originals_18"

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def response(value):
    assert value.get("isError") is not True
    return value.get("structuredContent") or json.loads(value["content"][0]["text"])

def main():
    plan = json.loads(HANDOFF.read_bytes())
    rows = []
    for index, pin in enumerate(plan["files"]):
        name = pin["name"]
        assert not name.startswith("/") and all(p not in ("", ".", "..") for p in name.split("/"))
        dest = OUT/name
        if index == 0:
            body = dest.read_bytes()
            info = response(json.loads((CHUNKS/"result_file_info.original.json").read_bytes()))
            page = response(json.loads((CHUNKS/"result_read.original.json").read_bytes()))
            assert base64.b64decode(page["data_base64"], validate=True) == body
            assert page["offset"] == 0 and page["next_offset"] == len(body) and page["eof"]
            assert page["version"] == info["version"] and page["size"] == len(body)
            assert page["chunk_sha256"] == hashlib.sha256(body).hexdigest()
            reads = 1
        else:
            prefix = f"{index:02d}"
            infopath = CHUNKS/(prefix+".info.json")
            if not infopath.exists():
                continue
            saved_info = json.loads(infopath.read_bytes())
            info = response(saved_info["normal_raw"])
            assert info["path"] == plan["remote_root"]+"/"+name
            assert info["size"] == pin["bytes"] and info["sha256"] == pin["sha256"]
            body = bytearray()
            paths = sorted(CHUNKS.glob(prefix+"_*.b64"))
            for number, path in enumerate(paths):
                meta = json.loads(path.with_suffix(".json").read_bytes())
                page = response(json.loads(path.with_suffix(".hraw.json").read_bytes()))
                block = base64.b64decode(path.read_text().removesuffix("\n"), validate=True)
                assert page["data_base64"] == path.read_text().removesuffix("\n")
                assert meta["name"] == name and meta["index"] == number
                assert meta["offset"] == page["offset"] == len(body)
                assert len(block) == meta["length"] == min(65535, pin["bytes"]-len(body))
                assert page["size"] == pin["bytes"] and page["path"] == info["path"]
                assert meta["version"] == page["version"] == info["version"]
                assert hashlib.sha256(block).hexdigest() == meta["sha256"] == page["chunk_sha256"]
                body.extend(block)
                assert meta["next_offset"] == page["next_offset"] == len(body)
                assert meta["eof"] == page["eof"] == (len(body) == pin["bytes"])
            if len(body) != pin["bytes"]:
                continue
            body = bytes(body)
            reads = len(paths)
        identity = digest(body)
        assert identity["bytes"] == pin["bytes"] and identity["sha256"] == pin["sha256"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            assert dest.read_bytes() == body
        else:
            with dest.open("xb") as stream:
                stream.write(body)
        rows.append({"name": name, **identity, "version": info["version"],
                     "normal_reads": reads, "local_path": str(dest)})
    report = {"schema": "memory18-local-byte-reception.v1", "files": rows,
              "complete": len(rows) == 18, "bytes": sum(r["bytes"] for r in rows),
              "normal_read_errors": len(list(CHUNKS.glob("error_*.json"))),
              "candidate_or_model_execution": False}
    target = ROOT/"MEMORY18_LOCAL_RECEPTION.json"
    target.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k != "files"}))

if __name__ == "__main__":
    main()
