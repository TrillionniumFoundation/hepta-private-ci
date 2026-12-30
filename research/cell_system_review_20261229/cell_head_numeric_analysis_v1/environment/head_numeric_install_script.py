from pathlib import Path
import sys,json,hashlib,subprocess
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985-review")
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()=="76985a647e30fd2144ee9ae471a1fa606c22fe4c"
assert subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True)==""
base={"codex-rs/hepta-neuron/src/cell_head.rs":"4cdaf66c4934cdae98b2d05861565726666f7068","codex-rs/hepta-neuron/src/shared_encoder.rs":"de693d7e60bbee25ce132f63c6c93d643e65f5a7","codex-rs/hepta-neuron/src/lib.rs":"460151dbc2521105b5242473e028296b9d4b5c02","codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs":"a7480cfb26e9340183aa3c2601e620bc46af47af"}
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
record={"schema":"hepta.cell-head-analysis.source-install.v1","base_commit":"76985a647e30fd2144ee9ae471a1fa606c22fe4c","base_blobs":base,"files":records,"source_status":subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True)}
(out/"SOURCE_INSTALL.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
