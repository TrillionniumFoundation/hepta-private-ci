import hashlib
import json
from pathlib import Path
root=Path(__file__).resolve().parent
p=json.loads((root/"SEEN_PROTOCOL.json").read_bytes())
for name,expected in {**p["source_files"],**p["control_sources"]}.items():
    raw=(root/name).read_bytes()
    if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=expected:
        raise ValueError("complete source pin differs: "+name)
print("Complete operational and manufactured-control source bytes verified.")
