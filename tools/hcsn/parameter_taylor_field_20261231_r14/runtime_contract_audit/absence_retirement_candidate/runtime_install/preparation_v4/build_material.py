"""Reproduce the plain JSON stdin body; no unpacking, imports or provider calls."""
import argparse,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--repository",required=True,type=Path)
p.add_argument("--output",required=True,type=Path)
a=p.parse_args()
here=Path(__file__).resolve().parent
m=json.loads((here/"MATERIAL_INPUTS.json").read_text())
files={}
for row in m["files"]:
 body=(a.repository/row["repository_path"]).read_bytes()
 assert len(body)==row["bytes"] and hashlib.sha256(body).hexdigest()==row["sha256"]
 files[row["name"]]={"sha256":row["sha256"],"bytes":len(body),"content":body.decode("utf-8")}
data=json.dumps({"schema":"hepta.hcsn.r14.private-runtime-material.v4","root":m["root"],"files":files},ensure_ascii=False,separators=(",",":")).encode()
assert len(data)==m["expected_payload_bytes"] and hashlib.sha256(data).hexdigest()==m["expected_payload_sha256"]
with a.output.open("xb") as f:f.write(data)
print(json.dumps({"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"candidate_imports":0,"provider_calls":0}))
