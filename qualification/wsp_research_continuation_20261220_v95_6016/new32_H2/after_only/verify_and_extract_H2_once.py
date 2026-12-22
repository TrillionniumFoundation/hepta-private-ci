"""Retain the one normal H2 export, with bounded byte verification only."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import stat
import zipfile

KEY = "wsp601614-capital-known160-excluded32-e3-c82-20261220-h2"
MIB = 1024 * 1024

def need(ok, reason):
    if not ok: raise ValueError(reason)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    p = argparse.ArgumentParser()
    for name in ("archive", "archive-bytes", "archive-sha256", "output"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    size = int(a.archive_bytes)
    need(0 < size <= 64 * MIB and len(a.archive_sha256) == 64 and
         all(c in "0123456789abcdef" for c in a.archive_sha256), "bounded actual archive identity")
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (256 * MIB, 256 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * MIB, 8 * MIB))
    source = Path(a.archive)
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size, "regular exact archive")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(size + 1)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "stable archive")
        need(pin(raw) == {"bytes": size, "sha256": a.archive_sha256}, "complete actual archive bytes")
    finally:
        os.close(fd)
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        items = z.infolist()
        need(len(items) == len({x.filename for x in items}) == 34, "exact 34-member normal export")
        expected_meta = {"COLLECTED_ROUTER_RECORD_CANONICAL.json", "EXPORT_MANIFEST.json"}
        names = {x.filename for x in items}
        need(expected_meta <= names and all(x.compress_type == zipfile.ZIP_DEFLATED and
             not x.is_dir() and not (x.flag_bits & 1) and (x.external_attr >> 16) == 0o100600 for x in items), "regular unencrypted exact export members")
        for x in items:
            name = Path(x.filename)
            need(not name.is_absolute() and ".." not in name.parts and
                 (x.filename in expected_meta or len(name.parts) == 2 and name.parts[0] in ("artifacts", "logs")), "member path scope")
            cap = 128 * 1024 if x.filename in expected_meta else 8 * MIB if name.parts[0] == "logs" else 65536 if name.name == "OUTPUT_INDEX.json" else 4 * MIB
            need(0 <= x.file_size <= cap, "member expanded byte bound")
        need(sum(x.file_size for x in items) <= 48 * MIB + 256 * 1024, "total expanded byte bound")
        manifest = json.loads(z.read("EXPORT_MANIFEST.json"))
        record = json.loads(z.read("COLLECTED_ROUTER_RECORD_CANONICAL.json"))
        need(manifest["schema"] == "wsp-H2-collected-export-v1" and manifest["request_id"] == KEY and
             record["request_id"] == KEY and record["state"] == "COLLECTED", "actual export identity")
        originals = manifest["original_files"]
        need(len(originals) == len({x["member"] for x in originals}) == 32 and
             {x["member"] for x in originals} == names - expected_meta, "all original artifact and log identities")
        expected = {x["member"]: {k: x[k] for k in ("bytes", "sha256")} for x in originals}
        output = Path(a.output)
        output.mkdir(mode=0o700, parents=False, exist_ok=False)
        (output / "artifacts").mkdir(mode=0o700)
        (output / "logs").mkdir(mode=0o700)
        actual = {}
        for x in items:
            b = z.read(x)
            need(len(b) == x.file_size, "expanded bytes")
            actual[x.filename] = pin(b)
            if x.filename in expected: need(actual[x.filename] == expected[x.filename], "original member byte identity")
            with (output / x.filename).open("xb") as f:
                f.write(b); f.flush(); os.fsync(f.fileno())
        receipt = {"schema": "H2-normal-export-byte-acceptance-v1", "archive": pin(raw),
                   "all_members": actual, "scientific_calls": 0, "model_or_tokenizer_loads": 0,
                   "quality_recomputed": False, "source_bytes_changed": False}
        b = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
        with (output / "ARCHIVE_BYTE_ACCEPTANCE.json").open("xb") as f:
            f.write(b); f.flush(); os.fsync(f.fileno())
        for directory in (output / "artifacts", output / "logs", output):
            d = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try: os.fsync(d)
            finally: os.close(d)
        print(json.dumps({"completed": True, "archive": pin(raw), "originals": len(originals),
                          "receipt": pin(b), "model_calls": 0}, sort_keys=True), flush=True)

if __name__ == "__main__": main()
