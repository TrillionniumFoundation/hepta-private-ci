from pathlib import Path
import sys,json,hashlib,subprocess
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82-review")
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()=="db82b5af77c018c494a44560387b2a820bea6e40"
assert subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True)==""
base={"codex-rs/hepta-neuron/src/lib.rs":"f3993aa40954e17bd34159393531b00cbcf274ce","codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs":"f752015a796dcf3db3e1edf3de1c89298c86ab7f"}
def git_sha(b):
 return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
for path,expected in base.items():
 assert git_sha((root/path).read_bytes())==expected
files=json.load(sys.stdin)
for item in files:
 path=root/item["path"];b=item["content"].encode()
 assert hashlib.sha256(b).hexdigest()==item["sha256"]
 assert git_sha(b)==item["git_blob"]
 if item["path"] not in base:
  assert not path.exists()
for item in files:
 path=root/item["path"];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(item["content"].encode())
records=[{k:v for k,v in x.items() if k!="content"} for x in files]
record={"schema":"hepta.cell-head-codec.source-install.v1","base_commit":"db82b5af77c018c494a44560387b2a820bea6e40","base_blobs":base,"files":records,"source_status":subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True)}
(out/"SOURCE_INSTALL.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
