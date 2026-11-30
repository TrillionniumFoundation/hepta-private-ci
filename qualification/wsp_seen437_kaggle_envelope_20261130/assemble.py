"""No network or scientific imports: build one new private, complete inline job."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
M=1<<20
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def rawjson(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def build(request_id,capacity,cohort,science_root,source_root=ROOT,mode="SEEN437_ORIGINAL"):
    source_root=Path(source_root);science_root=Path(science_root)
    p_raw=(source_root/"EXECUTION_PROFILE.json").read_bytes();p=json.loads(p_raw)
    if mode not in ("SEEN437_ORIGINAL","MANUFACTURED_CONTROL"):raise ValueError("explicit assembly scope")
    if p["status"]!=("FROZEN_FOR_ONE_SEEN437_KAGGLE_PREFLIGHT"if mode=="SEEN437_ORIGINAL"else "MANUFACTURED_CONTROL"):
        raise ValueError("DRAFT private assembly forbidden")
    for name,expected in p["source_files"].items():
        if pin((source_root/name).read_bytes())!=expected:raise ValueError("envelope source pin: "+name)
    files={"envelope/"+name:(source_root/name).read_bytes()for name in ("owner.py","entry.py","numeric.py","owned_group.py","mxcsr_reader.c")}
    files["envelope/EXECUTION_PROFILE.json"]=p_raw
    scientific=(science_root/"SEEN_PROTOCOL.json").read_bytes()
    if pin(scientific)!=p["scientific_protocol"]:raise ValueError("independent scientific protocol")
    q=json.loads(scientific)
    if q["source_files"]!=p["scientific_source_files"]or q["original_archives"]!=p["original_archives"]:
        raise ValueError("science source/input linkage")
    files["science/SEEN_PROTOCOL.json"]=scientific
    for name,expected in p["scientific_source_files"].items():
        value=(science_root/name).read_bytes()
        if pin(value)!=expected:raise ValueError("whole science source: "+name)
        files["science/"+name]=value
    for name,value in (("capacity",capacity),("cohort",cohort)):
        if pin(value)!=p["original_archives"][name]:raise ValueError("whole original archive "+name)
        files["input/"+name+".zip"]=value
    cfg=dict(schema="hepta-seen437-private-provider-request-v1",mode=mode,request_id=request_id,
        execution_profile=pin(p_raw),scientific_protocol=pin(scientific),capsule_files={n:pin(v)for n,v in files.items()})
    capsule=dict(config=cfg,files={n:dict(**pin(v),base64=base64.b64encode(v).decode())for n,v in files.items()})
    bootstrap=(source_root/"bootstrap.py").read_bytes()
    raw=bootstrap+b"\nrun(json.loads("+repr(json.dumps(capsule,separators=(",",":"))).encode()+b"))\n"
    if len(raw)>2*M:raise ValueError("complete private source2MiB")
    compile(raw,"seen437_private_job.py","exec")
    return raw,dict(schema="hepta-seen437-code-assembly-v1",request=cfg,provider_source=pin(raw),
        whole_input_bytes=sum(len(x)for x in files.values()),private_input_archives={n:p["original_archives"][n]for n in ("capacity","cohort")},
        new_entropy=0,scientific_calls=0,provider_calls=0)
if __name__=="__main__":
    request,capacity,cohort,science,target=sys.argv[1:]
    raw,receipt=build(request,Path(capacity).read_bytes(),Path(cohort).read_bytes(),science)
    path=Path(target)
    with path.open("xb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
    with path.with_suffix(".assembly.json").open("xb")as f:f.write(rawjson(receipt));f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(provider_source=pin(raw),new_entropy=0,scientific_calls=0)))
