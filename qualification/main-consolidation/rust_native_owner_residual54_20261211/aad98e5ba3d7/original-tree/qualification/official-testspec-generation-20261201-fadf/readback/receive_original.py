"""Download one exact original ZIP and run only the pinned authored reader."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.parse
import urllib.request

payload = json.load(sys.stdin)
reader_raw = payload["reader_source"].encode()
pins_raw = payload["source_pins"].encode()
if hashlib.sha256(reader_raw).hexdigest() != "9dbeb361596ef7458fdc108061a5d5879214554ae7b4a54f51807fa988de5d37":
    raise ValueError("authored reader identity")
if hashlib.sha256(pins_raw).hexdigest() != "52afb569d47c722cf30df27c2aff5434e9aad9ef6b4d9e4ae56ead147d074a20":
    raise ValueError("actual source-pin identity")
url = urllib.parse.urlsplit(payload["download_url"])
if url.scheme != "https" or not url.hostname or not url.hostname.endswith(".oaiusercontent.com"):
    raise ValueError("artifact receiver URL host")
os.umask(0o077)
work = Path(tempfile.mkdtemp(prefix="hepta-testspec-prep2-readback-"))
original = work / "ORIGINAL.zip"
with urllib.request.urlopen(payload["download_url"], timeout=45) as response:
    raw = response.read(4409267)
with original.open("xb") as handle:
    handle.write(raw)
if len(raw) != 4409266 or hashlib.sha256(raw).hexdigest() != "980e35cee77b0d96641be30931c70e235971affa4d22989aafe30319ee8a2f9e":
    raise ValueError("original preparation ZIP identity")
reader = work / "read_preparation.py"
with reader.open("xb") as handle:
    handle.write(reader_raw)
with (work / "SOURCE_PINS.json").open("xb") as handle:
    handle.write(pins_raw)
sys.argv = [str(reader), str(original), str(work / "readback")]
scope = {"__name__": "__main__", "__file__": str(reader)}
try:
    exec(compile(reader_raw, str(reader), "exec"), scope)
finally:
    print(json.dumps({"receiver_directory": str(work), "original_zip": str(original),
                      "original_bytes": len(raw), "original_sha256": hashlib.sha256(raw).hexdigest()}))
