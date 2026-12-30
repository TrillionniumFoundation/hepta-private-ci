import hashlib,json,os,stat,subprocess
from pathlib import Path
C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
A=C/"execution/shared_capture_three_setup_actual_rog_v1";R=C/"execution/shared_capture_three_setup_readback_v1"
T=C/"shared_capture_three_setup_transport_source_v1";Q=C/"shared_capture_three_setup_qualification_source_v1"
O=C/"shared_capture_three_setup_publication_preparation_v1"
assert not O.exists(),"new inventory directory required"
os.umask(0o077);O.mkdir(mode=0o700);records=[];findings=[]
def pin(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 b=p.read_bytes();z=p.stat();assert (s.st_size,s.st_mtime_ns)==(z.st_size,z.st_mtime_ns) and len(b)==s.st_size
 return b,{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def visit(v,t,p):
 if isinstance(v,dict):
  for k,x in v.items():
   if str(k).lower() in {"launch_nonce","lease_key","access_token","refresh_token","password","client_secret","api_key","authorization_header"}:findings.append({"original_path":str(p),"key_path":t+[str(k)],"value_sha256":hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()})
   visit(x,t+[str(k)],p)
 elif isinstance(v,list):
  for i,x in enumerate(v):visit(x,t+[str(i)],p)
def add(p,d,c):
 raw,ident=pin(p);assert not any(r["relative_path"]==d for r in records)
 r=dict(original_path=str(p),relative_path=d,category=c,**ident)
 if p.suffix in (".py",".md",".patch"):r["handwritten_lines"]=len(raw.decode().splitlines())
 if p.suffix==".json":
  try:visit(json.loads(raw),[],p)
  except json.JSONDecodeError:pass
 records.append(r)
pub=sorted(p for p in (A/"public_review").rglob("*") if p.is_file())
assert len(pub)==614,len(pub)
for p in pub:add(p,"original_public/"+p.relative_to(A/"public_review").as_posix(),"public_original")
for n in ("RESULT_SUMMARY_V1.json","ARTIFACT_REVIEW_V1.json","ROG_RUN_RECEIPT.json","ORIGINAL_RESULT_OVERVIEW.json","COLLECTION_BINDINGS_V1.json","H_STATUS_PUBLIC_V1.json","READ_ONLY_COLLECT_V1.py","OUTER_STDOUT.log","OUTER_STDERR.log"):add(R/n,"readonly_review/"+n,"runtime_readback")
for p in sorted(x for x in T.rglob("*") if x.is_file()):
 assert p.suffix in {".json",".md",".py",".patch",".txt"}
 add(p,"transport/"+p.relative_to(T).as_posix(),"frozen_transport")
for p in sorted(x for x in Q.iterdir() if x.is_file()):add(p,"qualification_metadata/"+p.name,"qualification_metadata")
for n in ("ROOT_ACTUAL_GATE_V1.json","ROOT_ACTUAL_READBACK_V1.json"):add(C/"root_three_actual_review_v1"/n,"root_actual_review/"+n,"root_actual_review")
for n in ("RUN_RECEIPT.json","RETENTION_MANIFEST.json","INCLUSIVE_CAPACITY.json"):add(A/n,"actual_outer/"+n,"actual_outer")
for r in records:
 _,now=pin(Path(r["original_path"]));assert now=={k:r[k] for k in ("bytes","sha256","git_blob_sha1")}
head=subprocess.check_output(["git","rev-parse","HEAD"],cwd="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/publication-main-20261229-v4",text=True).strip()
v=dict(schema="hepta.three-publication-original-inventory.v1",status="readonly_inventory",source_originals_unchanged=True,files=records,credential_key_findings=findings,checkout_head_observed=head,science_reruns=0,git_mutations=0)
b=(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
with (O/"ORIGINAL_INVENTORY_V1.json").open("xb") as f:f.write(b)
print(json.dumps(dict(path=str(O/"ORIGINAL_INVENTORY_V1.json"),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),files=len(records),public_originals=len(pub),total_bytes=sum(r["bytes"] for r in records),credential_findings=findings,long_source=[{"path":r["relative_path"],"lines":r["handwritten_lines"]} for r in records if r.get("handwritten_lines",0)>500],checkout_head=head),sort_keys=True))
