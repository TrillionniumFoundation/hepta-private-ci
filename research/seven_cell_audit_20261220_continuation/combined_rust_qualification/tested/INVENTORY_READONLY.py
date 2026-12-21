import json, hashlib, os, stat, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
b=Path("/home/qian-qi/hepta-seven-cell-4f93-combined-replay")
def info(p):
 d=p.read_bytes()
 return {"bytes":len(d),"sha256":hashlib.sha256(d).hexdigest()}
top=[{"path":p.name,"kind":"dir" if p.is_dir() else "file","bytes":p.stat().st_size} for p in sorted(b.iterdir())]
m=json.loads((b/"REPLAY_MANIFEST.json").read_bytes())
r=json.loads((b/"fresh_run1/replay_evidence/REPLAY_RESULT.json").read_bytes())
ret=b/"fresh_run1/replay_evidence/retained"
pins={str(p.relative_to(ret)):info(p) for p in sorted(ret.rglob("*")) if p.is_file()}
cs=r["commands"]
assert pins==cs[0]["retained_fixtures_after"]==cs[1]["retained_fixtures_before"]==cs[1]["retained_fixtures_after"]
assert cs[0]["retained_fixtures_before"]=={} and len(pins)==404
groups={}
for rel in ["prepared/preparation_evidence","fresh_run1/replay_evidence"]:
 root=b/rel; fs=[p for p in root.rglob("*") if p.is_file()]
 groups[rel]={"files":len(fs),"bytes":sum(p.stat().st_size for p in fs),"direct":[p.name for p in sorted(root.iterdir())]}
with zipfile.ZipFile(b/"combined_sources.zip") as z:
 assert z.read("REPLAY_MANIFEST.json")== (b/"REPLAY_MANIFEST.json").read_bytes()
 assert set(z.namelist())==set(m["files"])|{"REPLAY_MANIFEST.json"}
 for name,ex in m["files"].items():
  data=z.read(name)
  assert len(data)==ex["bytes"] and hashlib.sha256(data).hexdigest()==ex["sha256"],name
 ignores=[]
 for name in m["files"]:
  if name.endswith(".rs"):
   lines=z.read(name).decode().splitlines()
   for i,line in enumerate(lines):
    if "#[ignore" in line:
     ignores.append({"path":name,"line":i+1,"text":lines[i:i+4]})
print(json.dumps({"top":top,"groups":groups,"manifest_fields":{k:v for k,v in m.items() if k!="files"},"retained_count":len(pins),"retained_manifest_sha256":hashlib.sha256((json.dumps(pins,sort_keys=True,separators=(",",":"))+"\n").encode()).hexdigest(),"retained_bytes":sum(x["bytes"] for x in pins.values()),"source_payloads_verified":len(m["files"]),"source_zip":info(b/"combined_sources.zip"),"ignored_source_declarations":ignores},ensure_ascii=False,indent=2))
