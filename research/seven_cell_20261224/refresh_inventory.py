"""Rebuild the specified tip list from the first snapshot and successive recorded deltas."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

from inventory import main
from source_map import scan

HERE = Path(__file__).resolve().parent


def rebuild(late=False, asof1930=False, asof2045=False):
    asof1930 = asof1930 or asof2045
    old = gzip.decompress((HERE/"refs.tsv.gz").read_bytes()).decode().splitlines()
    lines = set(old)
    if len(lines)!=len(old):
        raise ValueError("duplicate row")
    stamp = "1930" if asof1930 else ("late" if late else "new")
    if asof2045:
        stamp = "2045"
    ordered = ["refs_delta.json"]
    if late or asof1930:
        ordered.append("refs_late_delta.json")
    if asof1930:
        ordered.append("refs_1930_delta.json")
    if asof2045:
        ordered.append("refs_2045_delta.json")
    for name in ordered:
        change = json.loads((HERE/name).read_bytes())
        omitted,added = set(change["omit"]),set(change["add"])
        if (not omitted<=lines or lines&added or len(omitted)!=len(change["omit"])
                or len(added)!=len(change["add"])):
            raise ValueError("invalid ref delta")
        lines = (lines-omitted)|added
    rows = {s.split("\t",1)[1]:s for s in lines}
    if len(rows)!=len(lines):
        raise ValueError("duplicate ref")
    raw = "".join(rows[k]+"\n" for k in sorted(rows)).encode()
    expected = json.loads((HERE/f"inventory_{stamp}.json").read_bytes())
    if sha256(raw).hexdigest()!=expected["snapshot_sha256"]:
        raise ValueError("wrong snapshot")
    return raw,expected


if __name__=="__main__":
    raw,expected = rebuild("--late" in sys.argv[1:], "--1930" in sys.argv[1:], "--2045" in sys.argv[1:])
    with tempfile.TemporaryDirectory() as name:
        refs = Path(name)/"snapshot.tsv"
        result = Path(name)/"inventory.json"
        refs.write_bytes(raw)
        main(refs,result)
        if json.loads(result.read_bytes())!=expected:
            raise ValueError("tree mismatch")
    print("ok",expected["branches"],"branches")
    if "--sources" in sys.argv[1:]:
        names = ("main","feat/cell-mem-credit-fcf2-20261224")
        actual = [scan(expected["selected"][n]["sha"]) for n in names]
        if actual!=json.loads((HERE/"source_map_new.json").read_bytes()):
            raise ValueError("source mismatch")
        print("ok pinned source trees")
