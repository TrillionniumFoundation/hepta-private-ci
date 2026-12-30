from pathlib import Path
import json,sys,hashlib,subprocess
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-coordinate-511")
data=json.load(sys.stdin)
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()=="511b648473c7c4adf1e1a2b227de03ae0963ac9c"
assert subprocess.check_output(["git","status","--short"],cwd=root)==b""
assert subprocess.check_output(["git","rev-parse","HEAD:codex-rs/hepta-intelligence/src/lib.rs"],cwd=root,text=True).strip()=="9ec0287ebf9474a23b2049ccd171d1692bdde427"
for item in data:
 p=root/item["path"]
 if p.name!="lib.rs": assert not p.exists()
 b=item["content"].encode()
 assert len(b)==item["size"] and hashlib.sha256(b).hexdigest()==item["sha256"]
 p.write_bytes(b)
record={"base_commit":"511b648473c7c4adf1e1a2b227de03ae0963ac9c","sources":[{k:v for k,v in i.items() if k!="content"} for i in data],"status":subprocess.check_output(["git","status","--short"],cwd=root,text=True)}
out=root.parent/"head-coordinate-511-review"/"INSTALL_RESULT.json"
out.write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
