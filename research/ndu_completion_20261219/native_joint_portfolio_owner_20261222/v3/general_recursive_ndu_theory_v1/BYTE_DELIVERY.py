import ast,hashlib,io,json,os,sys,tarfile
from pathlib import Path
p=json.load(sys.stdin); b=Path("/home/qian-qi/.cache/ndu-general-recursive-finite-dag-theory-282018167c22-v1/revision_02")
assert hashlib.sha256(Path("/home/qian-qi/.cache/ndu-general-recursive-finite-dag-theory-282018167c22-v1/SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="6117a4a3bed6cd063c4f320c9917744699061377ff7d5974d7a0bffcba8ea95f"
b.mkdir(exist_ok=False,mode=0o700); records=[]
def put(name,data):
 if isinstance(data,str):data=data.encode()
 path=b/name
 with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
 r={"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"lines":data.count(b"\n")};records.append(r);return r
for name,text in p["files"].items():
 assert Path(name).name==name
 if name.endswith(".json"):json.loads(text)
 if name.endswith(".py"):ast.parse(text,filename=name)
 put(name,text)
review={"schema":"hepta.recursive-ndu.finite-dag.review-scope.v1","status":"theoretical_source_only","native_sources_full_read":True,"symbolic_proofs_in_document":True,"new_models":0,"new_LP":0,"new_Bellman_runs":0,"new_interval_runs":0,"new_Native_runs":0,"new_Rust_tests":0,"byte_writer_only":True}
put("REVIEW_SCOPE.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
assert sum(len((b/r["path"]).read_text().splitlines()) for r in records)+1<500
put("SOURCE_MANIFEST.json",json.dumps({"schema":"hepta.recursive-ndu.finite-dag.source-manifest.v1","files":records.copy(),"publication_groups":[[r["path"] for r in records]+["SOURCE_MANIFEST.json"]]},sort_keys=True,separators=(",",":"))+"\n")
archive=b/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for r in records:
  data=(b/r["path"]).read_bytes();i=tarfile.TarInfo(r["path"]);i.size=len(data);i.mtime=0;i.mode=0o644;tar.addfile(i,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for m,r in zip(members,records):assert m.name==r["path"] and tar.extractfile(m).read()==(b/r["path"]).read_bytes()
def ident(path):
 data=path.read_bytes();return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
out={"manifest":ident(b/"SOURCE_MANIFEST.json"),"archive":ident(archive),"files":records,"total_source_lines":sum(len((b/r["path"]).read_text().splitlines()) for r in records),"executed_theory_algorithms":0}
with (b/"DELIVERY.json").open("x") as f:json.dump(out,f,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(out,sort_keys=True))
