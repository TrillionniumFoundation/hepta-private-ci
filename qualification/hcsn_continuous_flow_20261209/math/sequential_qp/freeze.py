"""Create one pre-run identity record without changing upstream evidence."""
from pathlib import Path
from hashlib import sha256
import json,datetime,re
p=Path(__file__).resolve().parent
def digest(path): return sha256(path.read_bytes()).hexdigest()
first=p.parent/'label_boundary'
pin={"saved.npz":"4534e7e194bc7fe76ec581c167451dc0f901b96932d7979fe9df10b7c4f66d27",
     "SOURCE_MANIFEST.json":"102c7b4c91185b0efa0034e3929450599aed501ad58faf99c568486a19a82bcd",
     "RESULT.json":"6c9d9e0904bcf13c3dfe5de1a7acf4e12715a77f04d59ea25ee0f6c4896b7382"}
for k,v in pin.items():
    if digest(first/k)!=v: raise ValueError(k)
paths=['PROTOCOL.md','head.py','freeze.py','qualify.py']
for k in paths[1:]: compile((p/k).read_text(),k,'exec')
raw=re.findall('[a-f0-9]{64}',(first/'PROTOCOL.md').read_text())
r={"schema":"hepta.hx.sequential.qp.frozen.v1","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
   "upstream_sha256":pin,"raw_blob_hashes":raw,"source_sha256":{k:digest(p/k) for k in paths}}
with (p/"SOURCE_MANIFEST.json").open("x") as f:
    json.dump(r,f,indent=2);f.write("\n")
print(digest(p/"SOURCE_MANIFEST.json"))
