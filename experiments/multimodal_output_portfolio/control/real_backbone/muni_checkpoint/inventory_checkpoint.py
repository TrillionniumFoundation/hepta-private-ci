#!/usr/bin/env python3
"""Restricted integrity and architecture inventory, with no neural forward."""
import argparse
from collections.abc import Mapping
import datetime,hashlib,json,os,platform,resource,time,traceback,urllib.request
from pathlib import Path
REPO="32V/MUNI"
REV="052aabbb6f07673a671edae187280a4196fb5917"
SIZE=1315848919
SHA="067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
TERMS={"LICENSE":"1e1cf977745c896c0f6ee0d18e94b93bcc5bf90c","NOTICE":"27fe1d325f98f3f4643f3ba5735584cffd2553dd","README.md":"02871cd60bbdcf94be81067e2b68a7a0dea277aa"}
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  while b:=f.read(1048576): h.update(b)
 return h.hexdigest()
def save(p,x): Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+"\n")
def url(name): return f"https://huggingface.co/{REPO}/resolve/{REV}/{name}"
def main(a):
 start=time.perf_counter(); out=Path(a.output); cache=Path(a.cache)
 if out.exists() and any(out.iterdir()): raise ValueError("Output must be new")
 out.mkdir(parents=True,exist_ok=True); cache.mkdir(parents=True,exist_ok=True)
 r=dict(schema="muni-checkpoint-inventory-v1",complete=False,repository=REPO,revision=REV,
  expected_bytes=SIZE,expected_sha256=SHA,source_sha256=sha(__file__),protocol_sha256=sha(a.protocol),
  python=platform.python_version(),utc_start=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  device="cpu",storage_mode="file_mmap",cloud_run=False,checkpoint_loaded=False,
  neural_forward_calls=0,training_steps=0,phases={},failures=[],unsupported=[],
  file_size_limit=list(resource.getrlimit(resource.RLIMIT_FSIZE)),resource_limits_modified=False)
 def guard():
  if time.perf_counter()-start>900: raise TimeoutError("900-second source bound")
 try:
  limit=resource.getrlimit(resource.RLIMIT_FSIZE)[0]
  if limit!=resource.RLIM_INFINITY and limit<SIZE: raise ValueError("File-size contract rejects checkpoint")
  termdir=out/"released_model_terms"; termdir.mkdir()
  for name,wanted in TERMS.items():
   data=urllib.request.urlopen(url(name),timeout=30).read(65537)
   actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
   if len(data)>65536 or actual!=wanted: raise AssertionError("Released text identity: "+name)
   (termdir/name).write_bytes(data)
  tick=time.perf_counter(); weight=cache/"muni_poe.pth"
  r["cache_hit"]=weight.exists()
  if weight.exists():
   if weight.stat().st_size!=SIZE or sha(weight)!=SHA: raise AssertionError("Cache identity")
  else:
   part=cache/"muni_poe.pth.part"
   if part.exists(): raise ValueError("Preserve existing partial; no blind retry")
   digest=hashlib.sha256(); count=0; progress=268435456
   with urllib.request.urlopen(url("muni_poe.pth"),timeout=60) as response,part.open("xb") as f:
    while block:=response.read(1048576):
     count+=len(block)
     if count>SIZE: raise AssertionError("Oversize response")
     f.write(block); digest.update(block)
     r["partial_download"]={"bytes":count,"sha256_prefix":digest.hexdigest()}
     if count>=progress:
      print(json.dumps({"phase":"download","bytes":count,"expected":SIZE}),flush=True); progress+=268435456
     if time.perf_counter()-tick>600: raise TimeoutError("600-second download bound")
     guard()
    f.flush(); os.fsync(f.fileno())
   if count!=SIZE or digest.hexdigest()!=SHA: raise AssertionError("Checkpoint content identity")
   part.replace(weight)
  r["phases"]["download_seconds"]=time.perf_counter()-tick
  save(out/"checkpoint_receipt.json",dict(repository=REPO,revision=REV,filename=weight.name,
   bytes=SIZE,sha256=SHA,url=url(weight.name),bundled_in_result=False,task_cache_retained=True,license="gemma"))
  import torch
  import numpy as np
  torch.set_num_threads(1); torch.set_grad_enabled(False)
  r.update(torch=torch.__version__,numpy=np.__version__)
  tick=time.perf_counter()
  cp=torch.load(weight,map_location="cpu",weights_only=True,mmap=True)
  r["phases"]["restricted_load_seconds"]=time.perf_counter()-tick; r["checkpoint_loaded"]=True
  rows=[]; scalars=[]; aliases={}; storage_bytes={}; groups={}; tick=time.perf_counter()
  def walk(v,key,depth=0):
   guard()
   if depth>32: raise ValueError("Container depth exceeds inventory contract")
   if isinstance(v,torch.Tensor):
    if v.layout!=torch.strided or v.is_quantized:
     r["unsupported"].append(dict(key=key,type="tensor_layout",layout=str(v.layout))); return
    storage=v.untyped_storage(); identity=(storage.data_ptr(),storage.nbytes())
    if identity not in aliases:
     sid=len(aliases); aliases[identity]=sid; storage_bytes[sid]=storage.nbytes()
    flat=v.detach().reshape(-1); digest=hashlib.sha256(); finite=True
    for begin in range(0,flat.numel(),1048576):
     chunk=flat[begin:begin+1048576].contiguous()
     if chunk.is_floating_point() or chunk.is_complex(): finite=finite and bool(torch.isfinite(chunk).all())
     digest.update(chunk.view(torch.uint8).numpy().tobytes()); guard()
    row=dict(key=key,shape=list(v.shape),dtype=str(v.dtype),numel=v.numel(),
      logical_bytes=v.numel()*v.element_size(),stride=list(v.stride()),
      storage_offset=v.storage_offset(),storage_id=aliases[identity],
      logical_bytes_sha256=digest.hexdigest(),all_finite=finite)
    rows.append(row)
    name=".".join(key.split(".")[:3]); g=groups.setdefault(name,dict(tensors=0,elements=0,logical_bytes=0))
    g["tensors"]+=1; g["elements"]+=row["numel"]; g["logical_bytes"]+=row["logical_bytes"]
   elif isinstance(v,Mapping):
    for k,x in v.items():
     if not isinstance(k,(str,int)): r["unsupported"].append(dict(key=key,type="mapping_key",key_type=type(k).__name__))
     else: walk(x,key+"."+str(k) if key else str(k),depth+1)
   elif isinstance(v,(list,tuple)):
    for i,x in enumerate(v): walk(x,key+"["+str(i)+"]",depth+1)
   elif v is None or isinstance(v,(bool,int,str)):
    scalars.append(dict(key=key,type=type(v).__name__,value=v[:2048] if isinstance(v,str) else v,
                       truncated=isinstance(v,str) and len(v)>2048))
   elif isinstance(v,float):
    scalars.append(dict(key=key,type="float",value=v if np.isfinite(v) else None,finite=bool(np.isfinite(v))))
   else: r["unsupported"].append(dict(key=key,type="safe_loaded_object",object_type=type(v).__name__))
  walk(cp,"")
  r["phases"]["tensor_inventory_seconds"]=time.perf_counter()-tick
  rows.sort(key=lambda x:x["key"])
  save(out/"tensor_inventory.json",dict(tensors=rows,scalar_metadata=scalars,
       unsupported=r["unsupported"],unique_storage_bytes_by_id=storage_bytes))
  r.update(tensors=len(rows),logical_tensor_elements=sum(x["numel"] for x in rows),
    logical_tensor_bytes=sum(x["logical_bytes"] for x in rows),unique_storages=len(aliases),
    unique_storage_bytes=sum(storage_bytes.values()),groups=groups,
    nonfinite_tensor_keys=[x["key"] for x in rows if not x["all_finite"]],
    scalar_metadata_entries=len(scalars),root_container_type=type(cp).__name__,
    root_keys=[str(k) for k in cp.keys()] if isinstance(cp,Mapping) else None)
  if not rows or r["unsupported"] or r["nonfinite_tensor_keys"] or len({x["key"] for x in rows})!=len(rows):
   raise AssertionError("Incomplete tensor inventory")
  r["complete"]=True
 except Exception:
  r["failures"].append(traceback.format_exc())
 r["seconds"]=time.perf_counter()-start
 usage=resource.getrusage(resource.RUSAGE_SELF)
 r["peak_rss_bytes"]=usage.ru_maxrss*1024
 r["process_cpu_seconds"]=usage.ru_utime+usage.ru_stime
 r["final_file_size_limit"]=list(resource.getrlimit(resource.RLIMIT_FSIZE))
 if r["file_size_limit"]!=r["final_file_size_limit"]:
  r["complete"]=False; r["failures"].append("Resource limit changed")
 save(out/"summary.json",r)
 files=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=sha(p))
        for p in sorted(out.rglob("*")) if p.is_file() and p.name!="artifact-manifest.json"]
 save(out/"artifact-manifest.json",dict(schema="muni-inventory-artifact-manifest-v1",
   complete=r["complete"],weights_bundled=False,external_checkpoint_sha256=SHA,files=files))
 print(json.dumps({k:r.get(k) for k in ("complete","checkpoint_loaded","tensors",
   "logical_tensor_elements","unique_storage_bytes","seconds","peak_rss_bytes","failures")}),flush=True)
 return 0 if r["complete"] else 4
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for name in ("protocol","cache","output"): p.add_argument("--"+name,required=True)
 raise SystemExit(main(p.parse_args()))
