"""Fixed, speaker-disjoint GRID natural audio/video/annotation subset (CC BY 4.0)."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path
import urllib.error
import zlib

from grid_ranges_v2 import GridArchive


def read(path):
    return json.loads(path.read_bytes())


def dump(path, obj):
    text = json.dumps(obj, sort_keys=True, indent=2) + "\n"
    if path.exists():
        if path.read_text() != text:
            raise ValueError("existing different metadata")
    else:
        path.write_text(text)


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def index_rows(root, name, speaker, suffix):
    rows = read(root / (name + ".index.json"))["members"]
    keep = {}
    for row in rows:
        parts = Path(row["name"]).parts
        stem = Path(row["name"]).stem
        if speaker in parts and "__MACOSX" not in parts and re.fullmatch(r"[blps][bgrw][abiw][a-z][z1-9][anps]", stem) and row["name"].endswith(suffix):
            if stem in keep:
                raise ValueError("ambiguous member " + stem)
            keep[stem] = row
    return keep


def get_member(root, asset):
    dest = root / "originals" / asset["speaker"] / (asset["stem"] + asset["extension"])
    dest.parent.mkdir(exist_ok=True, parents=True)
    row = asset["member"]
    def verify(data):
        if len(data) != row["size"] or f"{zlib.crc32(data):08x}" != row["crc32"]:
            raise ValueError("member CRC or size")
        return hash_bytes(data)
    if dest.exists():
        data = dest.read_bytes()
        return {**asset, "sha256": verify(data), "raw_bytes": len(data)}
    source = object.__new__(GridArchive)
    source.name = asset["archive"]
    source.url = "https://zenodo.org/records/3625687/files/" + source.name + "?download=1"
    source.requests = 0
    source.bytes_read = 0
    start = row["header_offset"]
    last = min(asset["archive_bytes"] - 1, start + 30 + 4096 + row["compressed"] - 1)
    # Independent immutable HTTP ranges. Truncate/resume only the transport, never a scientific row.
    def read_range(lo, hi):
        for attempt in range(6):
            try:
                part, length = source.fetch(lo, hi)
                if length != asset["archive_bytes"]:
                    raise ValueError("different remote archive length")
                return part
            except (urllib.error.URLError, EOFError, TimeoutError, ConnectionError) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                if attempt == 5:
                    if hi - lo > 16384 and isinstance(exc, EOFError):
                        mid=(lo+hi)//2
                        return read_range(lo,mid)+read_range(mid+1,hi)
                    raise
                delay = exc.headers.get("Retry-After","") if isinstance(exc, urllib.error.HTTPError) else ""
                time.sleep(float(delay) if delay.isdigit() else min(15,2**attempt))
    span = read_range(start, last)
    length = asset["archive_bytes"]
    if length != asset["archive_bytes"] or span[:4] != b"PK\x03\x04":
        raise ValueError("changed archive or local file header")
    fields = struct.unpack_from("<IHHHHHIIIHH", span)
    method = fields[3]
    namesize, extrasize = fields[-2:]
    if span[30:30 + namesize].decode() != row["name"] or method not in (0, 8):
        raise ValueError("member name or method")
    pos = 30 + namesize + extrasize
    compressed = span[pos:pos + row["compressed"]]
    if len(compressed) != row["compressed"]:
        raise ValueError("short member")
    data = zlib.decompress(compressed, -15) if method == 8 else compressed
    digest = verify(data)
    with dest.open("xb") as f:
        f.write(data)
    return {**asset, "sha256": digest, "raw_bytes": len(data)}


def main(root):
    assets = []
    cases = []
    for s in ("s1", "s2", "s3", "s4"):
        specs = [(s + ".zip", ".mpg"), ("audio_25k.zip", ".wav"), ("alignments.zip", ".align")]
        indexes = [index_rows(root, a, s, ext) for a, ext in specs]
        intersection = set.intersection(*(set(i) for i in indexes))
        if len(intersection) < 800:
            raise ValueError(f"{s} index intersection or naming {list(map(len,indexes))} {len(intersection)}")
        lengths = {a: read(root / (a + ".index.json"))["length"] for a, _ in specs}
        for color in "bgrw":
            for position in "abiw":
                pool = [stem for stem in intersection if stem[1:3] == color + position]
                pool.sort(key=lambda stem: hash_bytes(f"hepta-grid-192|{s}|{stem}".encode()))
                n = 4 if s in ("s1", "s2") else 2
                if len(pool) < n:
                    raise ValueError("stratum too small")
                for i, stem in enumerate(pool[:n]):
                    split = ("fit" if i < 3 else "selection") if n == 4 else "evaluation"
                    cases.append({"speaker": s, "stem": stem, "split": split})
                    for (name, ext), rows in zip(specs, indexes, strict=True):
                        assets.append({"speaker": s, "stem": stem, "extension": ext,
                                       "archive": name, "archive_bytes": lengths[name], "member": rows[stem]})
    if len(assets) != 576 or len(cases) != 192:
        raise AssertionError("fixed cohort")
    dump(root / "CASES.json", cases)
    dump(root / "SOURCE_SELECTION.json", assets)
    # Bound parallelism and honour provider rate limits. Each successful file is independently resumable.
    with ThreadPoolExecutor(3) as pool:
        originals = list(pool.map(lambda a: get_member(root, a), assets))
    dump(root / "ORIGINALS.json", originals)
    print(json.dumps({"cases": len(cases), "files": len(originals), "raw_bytes": sum(r["raw_bytes"] for r in originals),
                      "manifest": hash_bytes((root / "ORIGINALS.json").read_bytes())}), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
