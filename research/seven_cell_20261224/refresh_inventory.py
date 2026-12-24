"""Rebuild the second tip list from the first snapshot and the recorded delta."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

from inventory import main
from source_map import scan

HERE = Path(__file__).resolve().parent


def rebuild(late=False):
    old = gzip.decompress((HERE/"refs.tsv.gz").read_bytes()).decode().splitlines()
    change = json.loads((HERE/"refs_delta.json").read_bytes())
    omitted,added = set(change["omit"]),set(change["add"])
    if not omitted<=set(old) or set(old)&added:
        raise ValueError("invalid ref delta")
    lines = (set(old)-omitted)|added
    if late:
        later = json.loads((HERE/"refs_late_delta.json").read_bytes())
        previous,current = set(later["omit"]),set(later["add"])
        if not previous<=lines or lines&current:
            raise ValueError("invalid later delta")
        lines = (lines-previous)|current
    rows = {s.split("\t",1)[1]:s for s in lines}
    if len(rows)!=len(lines):
        raise ValueError("duplicate ref")
    raw = "".join(rows[k]+"\n" for k in sorted(rows)).encode()
    expected = json.loads((HERE/("inventory_late.json" if late else "inventory_new.json")).read_bytes())
    if sha256(raw).hexdigest()!=expected["snapshot_sha256"]:
        raise ValueError("wrong snapshot")
    return raw,expected


if __name__=="__main__":
    raw,expected = rebuild("--late" in sys.argv[1:])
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
