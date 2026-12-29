"""Rebuild five frozen points of both layouts for byte-level accounting."""
from base64 import b64encode
import gzip
import json
from pathlib import Path
import runpy
import tempfile

P = Path(__file__).resolve().parent
code = runpy.run_path(str(P/"run425.py"))
m = code["PROGRAM"]
cases = json.loads((P/"observed425.json").read_bytes())["trials"]
out = {}
for trial in cases:
    n, mode = trial["prefix"], trial["mode"]
    tag = mode+str(n)
    pairs = sum(code["sequence"][:n],[])
    frame_pin = bytes.fromhex(code["pins"]["frame_sha256"][n-1]) if n else bytes(32)
    heads = code["identity"]+bytes([n])+frame_pin
    with tempfile.TemporaryDirectory(dir=P) as folder:
        root = Path(folder)
        m["stage"](root,mode,code["index"],pairs,heads)
        path = root/tag
        if m["metric"](path) != trial["cold"]["storage"]:
            raise ValueError("different SQLite or zlib representation")
        out[tag] = b64encode(gzip.compress(path.read_bytes(),mtime=0)).decode("ascii")
print(json.dumps(out,sort_keys=True,indent=2))
