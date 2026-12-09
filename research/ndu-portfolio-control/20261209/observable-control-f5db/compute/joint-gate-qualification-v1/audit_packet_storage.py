"""Inspect persisted tensor storages without displaying any tensor values."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,os,time
import torch
torch.set_num_threads(1)
ROOT=Path("/home/qq/HeptaRuntimeTasks/ndu-joint-gate-qualification-f5db-ai395-v1")
OUT=ROOT/"output"
CANDIDATE=Path("/home/qq/HeptaRuntimeTasks/ndu-rr-constrained-training-b388-ai395-v2/blocks/TRAIN/cv_fixed_risk-seed202612091801/7/FINAL.pt")
ANCESTOR=Path("/home/qq/HeptaRuntimeTasks/ndu-media-cv-b388-linux-v2/admitted/ancestors/checkpoints/hepta-17-32/MODEL.pt")
WRITER=Path("/home/qq/HeptaRuntimeTasks/ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source/experiments/multimodal_output_portfolio/joint_hepta_20261029/recursive_hepta_worker_v1.py")
def require(ok,message):
    if not ok: raise ValueError(message)
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda:f.read(1<<20),b""):h.update(part)
    return h.hexdigest()
def walk(value,path=""):
    if isinstance(value,torch.Tensor):
        yield path,value
    elif isinstance(value,dict):
        for k,v in value.items(): yield from walk(v,path+"/"+str(k))
    elif isinstance(value,(list,tuple)):
        for i,v in enumerate(value): yield from walk(v,path+"/"+str(i))
def storage(value):
    untyped=value.untyped_storage(); n=untyped.nbytes()
    b=torch.empty(0,dtype=torch.uint8).set_(untyped,0,(n,),(1,)).numpy().tobytes()
    return n,hashlib.sha256(b).hexdigest()
def write(path,value):
    with path.open("x") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
require(sha(CANDIDATE)=="d32f3e0b325222770d96528685ec67d237d40e46005b900539b154bf7d0dfef1","candidate checkpoint identity")
require(sha(ANCESTOR)=="61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c","ancestor checkpoint identity")
require(sha(WRITER)=="48003f7a9744d9a6d317caffb537aa3bedf6ce27f713e61f4c316894252ea881","original packet writer identity")
writer_text=WRITER.read_text()
require("return value.detach().cpu().clone()" in writer_text and "payload = detached_tree(value)" in writer_text,"writer clone semantics")
c=torch.load(CANDIDATE,map_location="cpu",weights_only=True)
a=torch.load(ANCESTOR,map_location="cpu",weights_only=True)
require("model" in c and "optimizer" in c,"candidate checkpoint schema")
require("model" in a,"ancestor checkpoint schema")
private=defaultdict(set);private_counts=Counter()
for role,tree,convert in (("candidate_model",c["model"],False),("candidate_Adam",c["optimizer"],False),("ancestor_model",a["model"],False),("ancestor_model_float64_conversion",a["model"],True)):
    for name,tensor in walk(tree):
        if convert and tensor.is_floating_point(): tensor=tensor.to(torch.float64)
        private[storage(tensor)].add(role);private_counts[role]+=1
manifest=json.loads((OUT/"ALL_FILES.json").read_bytes())
files=[];totals=Counter();by_kind=defaultdict(Counter);matches=[];anomalies=[]
for name,record in manifest["files"].items():
    if Path(name).suffix!=".pt": continue
    p=OUT/name;require(sha(p)==record["sha256"],"packet file hash")
    value=torch.load(p,map_location="cpu",weights_only=True)
    rows=[]
    for field,tensor in walk(value):
        n,digest=storage(tensor)
        logical=tensor.numel()*tensor.element_size()
        offset=tensor.storage_offset()
        dense=n==logical and offset==0
        match=sorted(private.get((n,digest),set()))
        row={"field":field,"shape":list(tensor.shape),"stride":list(tensor.stride()),"dtype":str(tensor.dtype),"storage_nbytes":n,"logical_nbytes":logical,"storage_offset_elements":offset,"storage_sha256":digest,"contiguous":tensor.is_contiguous(),"exact_sized_zero_offset_storage":dense,"private_reference_hash_roles":match}
        rows.append(row)
        totals["tensor_views"]+=1;totals["logical_bytes_counting_views"]+=logical;totals["storage_bytes_counting_views"]+=n
        by_kind[Path(name).name]["tensor_views"]+=1
        if not dense:
            totals["expanded_or_offset_storages"]+=1
            anomalies.append({"path":name,**row})
        if match:
            constant=tensor.numel()==0 or bool(torch.all(tensor==tensor.reshape(-1)[0]))
            matches.append({"path":name,"field":field,"roles":match,"logical_tensor_constant":constant,"storage_nbytes":n,"exact_sized_zero_offset_storage":dense})
            totals["matching_private_reference_hashes"]+=1
            if not constant:totals["matching_nonconstant_private_reference_hashes"]+=1
    files.append({"path":name,"sha256":record["sha256"],"bytes":record["bytes"],"tensors":rows})
report={"schema":"hepta.original-numeric-packet-storage-audit.v1","passed_no_hidden_storage":not anomalies,"original_all_files_sha256":sha(OUT/"ALL_FILES.json"),"source_writer_sha256":sha(WRITER),"source_writer_tensor_copy":"value.detach().cpu().clone() recursively before torch.save","safe_loader":"torch.load(map_location=cpu, weights_only=True)","private_reference_files_sha256":{"candidate":sha(CANDIDATE),"ancestor":sha(ANCESTOR)},"private_reference_tensor_counts":dict(private_counts),"comparison_method":"full persisted untyped-storage bytes SHA256 plus byte length; loaded-process pointers are not treated as original identities","private_reference_values_emitted":False,"new_neural_forwards":0,"new_optimizer_updates":0,"OS_scientific_draws":0,"alpha_reserved":False,"pt_file_count":len(files),"totals":dict(totals),"by_packet_kind":{k:dict(v) for k,v in by_kind.items()},"expanded_or_offset_storage_details":anomalies,"private_hash_match_details":matches,"files":files,"observed_unix":time.time()}
write(ROOT/"PT_STORAGE_AUDIT.json",report)
summary={k:v for k,v in report.items() if k not in ("files","private_hash_match_details")}
summary["private_hash_match_count"]=len(matches)
summary["all_private_hash_matches_are_logically_constant"]=all(x["logical_tensor_constant"] for x in matches)
write(ROOT/"PT_STORAGE_AUDIT_SUMMARY.json",summary)
print(json.dumps(summary,sort_keys=True))
