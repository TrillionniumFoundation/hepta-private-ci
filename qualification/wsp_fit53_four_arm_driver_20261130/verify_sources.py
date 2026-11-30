"""Full source readback for the manufactured control, before importing NumPy."""
import hashlib
import json
from pathlib import Path
root=Path(__file__).resolve().parent
p=json.loads((root/"DRIVER_PROTOCOL.json").read_bytes())
for name,expected in p["source_files"].items():
    raw=(root/name).read_bytes()
    if dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())!=expected:
        raise ValueError("full source mismatch: "+name)
print(json.dumps(dict(source_files_verified=len(p["source_files"]),
    status=p["status"],actual_private_checkpoints=0,actual_fresh_worlds=0)))
