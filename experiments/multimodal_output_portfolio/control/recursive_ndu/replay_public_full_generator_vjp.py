#!/usr/bin/env python3
"""Published-byte migration replay; original scientific gates stay unchanged."""
import argparse,hashlib,importlib.util,json,signal,subprocess,sys,time,traceback
from pathlib import Path,PurePosixPath
from types import SimpleNamespace

SNAPSHOT="d15ad99f992ccaf90cb3683688a79843bf0fc824"
TREE="858ba9bb5cf55d8e409acf383010c3b5a9dee2d5"
INVENTORY_SHA="fc385dbe1517ec48f7cd26f735d526e2c5e58e0fae8609d590072eeb7ffcd9b7"
BODY_SHA="2c21f9674ed18bc281208343b82558efd5dcac5bff6ba994ba563538acf7f61d"
BODY_BLOB="21932ef426a7a3a5f1addd489e7d6bc5f5a5db4b"
PROTOCOL_BLOB="f82e732889eee3d295f73d049d8c7bc41f59a351"
ORIGINAL_SOURCE_SHA="daee72fda48f4c71edd97bfaf691a08de598619a33a2ee4fd03e7986b7615da0"
PUBLIC_MANIFESTS={
 "original":"520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d",
 "residual":"9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a",
 "recursive":"038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80",
 "fixed_settlement":"79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d",
 "h2_head_vjp":"5361a2823cec44dea18185a6557d260cd0071d72826c61fb85842b26f73d0df4",
 "full_generator_vjp":"dc46043b43b6d04d3dd4d635c4f0bfb93782edabf919e5bec61041770ebbe646"}
ORIGINAL_MANIFESTS=PUBLIC_MANIFESTS|{
 "h2_head_vjp":"cebc8a4c25739ce2e4b33d09d1e730ecaf24dccb04db6a38196a13edabae9e97",
 "full_generator_vjp":"cf0ff9ef504df587b347028410a1a71421251cb5f287798f82bd073a5ac55739"}

def sha(b): return hashlib.sha256(b).hexdigest()
def gitblob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def save(p,v): p.write_text(json.dumps(v,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def relative(s):
 p=PurePosixPath(s)
 if p.is_absolute() or any(x in ("",".","..") for x in p.parts): raise ValueError("invalid relative path")
 return str(p)
def gitread(root,path):
 path=relative(path)
 if not path.startswith("experiments/multimodal_output_portfolio/"): raise ValueError("outside declared tree")
 return subprocess.run(["git","-C",str(root),"show",SNAPSHOT+":"+path],
  check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30).stdout
def put(path,data,size,identity):
 if len(data)!=size or sha(data)!=identity: raise ValueError("published byte mismatch: "+path.name)
 if path.exists(): raise ValueError("refuse existing input")
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
def segment(s):
 return s[s.index("        torch.set_num_threads(1);"):s.index('\nif __name__=="__main__":')]
def timeout(signum,frame): raise TimeoutError("science exceeded 300 seconds")

def main(args):
 started=time.perf_counter(); root=Path(args.work_root).resolve(); checkout=Path(args.git_root).resolve()
 inventory=Path(args.inventory).resolve(); bodypath=Path(args.body).resolve(); protocol=Path(args.protocol).resolve()
 if root==checkout or root.is_relative_to(checkout) or checkout.is_relative_to(root): raise ValueError("checkout overlap")
 if any(root==p or p.is_relative_to(root) for p in (inventory,bodypath,protocol)): raise ValueError("frozen input overlap")
 if root.exists() and any(root.iterdir()): raise ValueError("work root must be absent or empty")
 root.mkdir(parents=True,exist_ok=True)
 report=dict(schema="ndu-public-full-generator-vjp-replay-v1",complete=False,snapshot_commit=SNAPSHOT,
  snapshot_tree=TREE,inventory_sha256=INVENTORY_SHA,body_sha256=BODY_SHA,
  entry_sha256=sha(Path(__file__).read_bytes()),new_training_steps=0,new_heldout_samples=0,
  original_source_or_gate_modified=False,comparison_tolerance="exact dtype, shape, C-order bytes; no tolerance",
  interpretation="Same opened requests; migration replay is not independent science.",array_comparisons=[],failures=[])
 bindings=[]
 try:
  raw=inventory.read_bytes()
  if len(raw)!=86601 or sha(raw)!=INVENTORY_SHA: raise ValueError("inventory exact byte gate")
  inv=json.loads(raw)
  if (inv["snapshot_commit"],inv["snapshot_tree"],inv["repository"])!=(SNAPSHOT,TREE,"TrillionniumFoundation/hepta-private-ci"):
   raise ValueError("inventory snapshot")
  if set(inv["families"])!=set(PUBLIC_MANIFESTS) or len(inv["sources"])!=13: raise ValueError("inventory coverage")
  tree=subprocess.run(["git","-C",str(checkout),"rev-parse",SNAPSHOT+"^{tree}"],
   check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30).stdout.decode().strip()
  if tree!=TREE: raise ValueError("Git tree binding")
  if gitblob(protocol.read_bytes())!=PROTOCOL_BLOB: raise ValueError("frozen protocol")
  bodybytes=bodypath.read_bytes()
  if len(bodybytes)!=21523 or sha(bodybytes)!=BODY_SHA or gitblob(bodybytes)!=BODY_BLOB: raise ValueError("frozen public body")
  report["protocol_sha256"]=sha(protocol.read_bytes())
  sources=root/"sources";inputs=root/"inputs";aliases={"base":"base.py","residual":"residual.py","checkpoint_reader":"checkpoint_reader.py"}
  seen=set()
  for row in inv["sources"]:
   name=aliases.get(row["executed_stage_name"],row["executed_stage_name"])
   if name in seen or Path(name).name!=name: raise ValueError("source alias")
   seen.add(name);data=gitread(checkout,row["repository_path"])
   if gitblob(data)!=row["git_blob"]: raise ValueError("source Git blob")
   path=sources/name;put(path,data,row["bytes"],row["sha256"])
   bindings.append(dict(relative_path=str(path.relative_to(root)),repository_path=row["repository_path"],
    bytes=len(data),sha256=sha(data),kind="source"))
  original=(sources/"audit_full_generator_vjp.py").read_bytes()
  if sha(original)!=ORIGINAL_SOURCE_SHA: raise ValueError("original source")
  if b'H2_MANIFEST="cebc8a4c25739ce2e4b33d09d1e730ecaf24dccb04db6a38196a13edabae9e97"' not in original:
   raise ValueError("original exact gate changed")
  oldsegment=segment(original.decode())
  if segment(bodybytes.decode())!=oldsegment: raise ValueError("numerical loop changed")
  report["identical_numerical_segment_sha256"]=sha(oldsegment.encode())
  members=numeric=memberbytes=numericbytes=0
  for family,declaration in inv["families"].items():
   if declaration["public_manifest_sha256"]!=PUBLIC_MANIFESTS[family]: raise ValueError("public manifest contract")
   if declaration["original_manifest_sha256"]!=ORIGINAL_MANIFESTS[family]: raise ValueError("original manifest lineage")
   raw=gitread(checkout,declaration["public_manifest_path"]);path=inputs/family/"artifact-manifest.json"
   put(path,raw,declaration["public_manifest_bytes"],PUBLIC_MANIFESTS[family])
   bindings.append(dict(relative_path=str(path.relative_to(root)),repository_path=declaration["public_manifest_path"],
    bytes=len(raw),sha256=sha(raw),kind="manifest"))
   manifest=json.loads(raw);declared={r["path"]:r for r in declaration["files"]};listed={r["path"]:r for r in manifest["files"]}
   if len(declared)!=len(declaration["files"]) or len(listed)!=len(manifest["files"]) or set(declared)!=set(listed):
    raise ValueError("manifest full member set")
   for name,row in declared.items():
    if relative(name)!=name or Path(name).name!=name: raise ValueError("unexpected nested member")
    check=listed[name]
    if (check["bytes"],check["sha256"])!=(row["public_bytes"],row["public_sha256"]): raise ValueError("manifest member binding")
    if row["repository_path"]!=declaration["repository_path"]+"/"+name: raise ValueError("member path mapping")
    if row["numeric_artifact"]:
     if not row["original_bytes_preserved"] or (row["public_bytes"],row["public_sha256"])!=(row["original_bytes"],row["original_sha256"]):
      raise ValueError("numeric original bytes changed")
     numeric+=1;numericbytes+=row["public_bytes"]
    data=gitread(checkout,row["repository_path"]);path=inputs/family/name
    put(path,data,row["public_bytes"],row["public_sha256"]);members+=1;memberbytes+=len(data)
    bindings.append(dict(relative_path=str(path.relative_to(root)),repository_path=row["repository_path"],
     bytes=len(data),sha256=sha(data),kind="numeric" if row["numeric_artifact"] else "metadata"))
  if (members,numeric,memberbytes,numericbytes)!=(138,117,80640404,74038970): raise ValueError("public byte coverage")
  report["materialized"]=dict(sources=13,families=6,members=members,member_bytes=memberbytes,
   numeric_members=numeric,numeric_bytes=numericbytes,manifests=6,sealed_sample_deserialization=False)
  save(root/"materialization.json",dict(snapshot_commit=SNAPSHOT,bindings=bindings))
  sys.path.insert(0,str(sources))
  spec=importlib.util.spec_from_file_location("public_vjp_body",bodypath);body=importlib.util.module_from_spec(spec);spec.loader.exec_module(body)
  science=root/"scientific_results"
  call=SimpleNamespace(public_sources=str(sources),public_inputs=str(inputs),base_source=str(sources/"base.py"),
   residual_source=str(sources/"residual.py"),protocol=str(protocol),output=str(science))
  oldhandler=signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,300);tick=time.perf_counter()
  try: code=body.main(call)
  finally:
   signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,oldhandler)
  report["scientific_seconds"]=time.perf_counter()-tick
  summary=json.loads((science/"summary.json").read_text())
  report["scientific_summary_sha256"]=sha((science/"summary.json").read_bytes())
  report["scientific_completion"]={k:summary.get(k) for k in ("complete","cells","request_direction_checks",
   "mean_direction_checks","full_mean_parameter_partials","registered_parameters","parameter_tensors",
   "directions_per_cell","elapsed_seconds","fatal_error")}
  if code!=0 or not summary["complete"] or (summary["cells"],summary["request_direction_checks"],summary["mean_direction_checks"])!=(12,52992,1656):
   raise AssertionError("complete original scientific replay")
  import numpy as np
  arraycount=valuecount=0
  for mode in ("hepta","ordinary"):
   for arm in ("latest","initial_only"):
    name=f"full_generator_vjp_11_{mode}_{arm}.npz";current=science/name;reference=inputs/"full_generator_vjp"/name;rows=[]
    with np.load(current,allow_pickle=False) as actual,np.load(reference,allow_pickle=False) as old:
     if len(actual.files)!=len(set(actual.files)) or len(old.files)!=len(set(old.files)) or set(actual.files)!=set(old.files):
      raise AssertionError("all array names must match")
     for key in sorted(old.files):
      a,b=actual[key],old[key]
      if a.dtype.kind not in "biufc" or b.dtype.kind not in "biufc": raise AssertionError("non-numeric scientific array")
      finite=bool(np.isfinite(a).all() and np.isfinite(b).all());same_type=a.dtype==b.dtype;same_shape=a.shape==b.shape
      ab,bb=a.tobytes(order="C"),b.tobytes(order="C");exact=finite and same_type and same_shape and ab==bb
      row=dict(array=key,dtype=str(a.dtype),shape=list(a.shape),size=int(a.size),finite=finite,
       same_dtype=same_type,same_shape=same_shape,exact_bytes=exact,actual_bytes_sha256=sha(ab),original_bytes_sha256=sha(bb))
      rows.append(row);arraycount+=1;valuecount+=int(a.size)
      if not exact: report["failures"].append(dict(file=name,**row))
    ac,bc=current.read_bytes(),reference.read_bytes()
    report["array_comparisons"].append(dict(file=name,arrays=rows,actual_npz_sha256=sha(ac),
     original_npz_sha256=sha(bc),npz_container_bytes_equal=ac==bc))
  for row in bindings:
   data=(root/row["relative_path"]).read_bytes()
   if len(data)!=row["bytes"] or sha(data)!=row["sha256"]: raise AssertionError("immutable input changed")
  if sha(inventory.read_bytes())!=INVENTORY_SHA or sha(bodypath.read_bytes())!=BODY_SHA or gitblob(protocol.read_bytes())!=PROTOCOL_BLOB:
   raise AssertionError("entry binding changed")
  if sha(Path(__file__).read_bytes())!=report["entry_sha256"]: raise AssertionError("entry source changed")
  report.update(complete=not report["failures"],compared_arrays=arraycount,compared_values=valuecount,
   all_materialized_bytes_rechecked=True,all_original_npz_arrays_exact=not report["failures"])
 except Exception as error:
  report["complete"]=False;report["fatal_error"]=type(error).__name__+": "+str(error);report["traceback"]=traceback.format_exc()
 report["elapsed_seconds"]=time.perf_counter()-started
 save(root/"public_replay_analysis.json",report)
 compact={k:v for k,v in report.items() if k not in ("array_comparisons","traceback")}
 compact["array_files"]=[{k:v for k,v in row.items() if k!="arrays"}|dict(array_count=len(row["arrays"]),
  all_exact=all(a["exact_bytes"] for a in row["arrays"])) for row in report["array_comparisons"]]
 save(root/"public_replay_summary.json",compact)
 files=[dict(path=str(p.relative_to(root)),bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
  for p in sorted(root.rglob("*")) if p.is_file() and not p.is_relative_to(root/"inputs")
  and not p.is_relative_to(root/"sources") and p.name!="artifact-manifest.json"]
 p=root/"scientific_results"/"artifact-manifest.json"
 if p.exists(): files.append(dict(path=str(p.relative_to(root)),bytes=p.stat().st_size,sha256=sha(p.read_bytes())))
 save(root/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",files=files,
  entry_sha256=report["entry_sha256"],body_sha256=BODY_SHA,protocol_sha256=report.get("protocol_sha256"),
  inventory_sha256=INVENTORY_SHA))
 print(json.dumps({k:report.get(k) for k in ("complete","compared_arrays","compared_values","elapsed_seconds","fatal_error")}))
 return 0 if report["complete"] else 4

if __name__=="__main__":
 p=argparse.ArgumentParser()
 for name in ("git-root","inventory","body","protocol","work-root"): p.add_argument("--"+name,required=True)
 raise SystemExit(main(p.parse_args()))
