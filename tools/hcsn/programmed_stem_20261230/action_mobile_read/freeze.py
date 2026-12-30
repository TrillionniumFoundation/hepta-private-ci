from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent
files=["PROTOCOL_ZH.md","SOURCES.json","Compile.java","ReadActivity.java","ReadTest.java","fetch.py","policy.py","run.py","../action_semantic_v2/LOCK.json","../table_bridge/PAYLOAD.base64"]
raw=json.dumps({s:hashlib.sha256((root/s).read_bytes()).hexdigest() for s in files},indent=2,sort_keys=True)+"\n"
p=root/"LOCK.json"
if not p.exists():p.write_text(raw)
if p.read_text()!=raw:raise ValueError("changed")
print(hashlib.sha256(raw.encode()).hexdigest())
