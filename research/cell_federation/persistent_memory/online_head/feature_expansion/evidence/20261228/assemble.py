#!/usr/bin/env python3
"""Verify and assemble the unchanged evidence ZIP from committed transport parts."""
import hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parent
manifest=json.loads((root/"PARTS.json").read_bytes())
parts=[]
offset=0
for item in manifest["parts"]:
    name=item["name"]
    if pathlib.PurePosixPath(name).name!=name:raise ValueError("nonlocal part path")
    raw=(root/name).read_bytes()
    if item["offset"]!=offset or len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:raise ValueError("part mismatch: "+name)
    parts.append(raw);offset+=len(raw)
raw=b"".join(parts)
if len(raw)!=manifest["archive"]["bytes"] or hashlib.sha256(raw).hexdigest()!=manifest["archive"]["sha256"]:raise ValueError("whole archive mismatch")
output=root/"EVIDENCE.zip"
if output.exists():
    if output.read_bytes()!=raw:raise ValueError("different output already exists")
else:
    with output.open("xb") as stream:stream.write(raw)
print(json.dumps({"file":str(output),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"verified_parts":len(parts)}))
