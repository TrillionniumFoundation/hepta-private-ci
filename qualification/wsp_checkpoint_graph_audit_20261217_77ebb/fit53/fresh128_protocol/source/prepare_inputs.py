"""Prepare immutable fresh128 inputs; no RNG, Actor, solver or world generation."""
from pathlib import Path
import copy,datetime,gzip,hashlib,io,json,shutil,sys
import numpy as np
from fractions import Fraction as F
BASE=Path("/workspace/scratch/77ebb15844ef")
ROOT=Path("/tmp/wsp77_fresh128")
OLD=BASE/"joint196_repair"
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,obj,gz=False):
    b=canonical(obj)+b"\n"
    if gz:b=gzip.compress(b,mtime=0)
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(b)
    return {"bytes":len(b),"sha256":sha(b)}
def cp(src,dst):
    b=Path(src).read_bytes();dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open("xb") as f:f.write(b)
    return {"bytes":len(b),"sha256":sha(b)}
def signature(public):
    return json.dumps({k:v for k,v in public.items() if k not in ("id","packets","packet_sha256")},sort_keys=True,separators=(",",":"))
def sigrows(path):
    out=[]
    for line in Path(path).read_bytes().splitlines():
        row=json.loads(line)
        if isinstance(row,str):out.append(row)
        elif "signature" in row:out.append(row["signature"])
        elif "public" in row:out.append(signature(row["public"]))
        else:raise ValueError("unknown signature row")
    return out
def main():
    inputs=ROOT/"inputs";inputs.mkdir(exist_ok=False)
    source=OLD/"private/source"
    for p in sorted((source/"original_sources").iterdir()):
        assert p.is_file();cp(p,inputs/"original_sources"/p.name)
    for name in ("common.py","fixed_value_core.py","limits.py","original.py"):
        cp(source/"vendor"/name,inputs/"vendor"/name)
    cp(source/"run_experiment.py",inputs/"run_experiment.py")
    parentraw=(source/"private/fit_53_A.json.gz").read_bytes()
    assert sha(parentraw)=="f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd"
    parent=json.loads(gzip.decompress(parentraw))
    assert sha(canonical(parent))=="a8ee86a325ff01069177f33b3c7f617d5d2fa7135336779d99a261e43a1a3ea2"
    candidate_path=OLD/"factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"
    candidate_raw=candidate_path.read_bytes()
    assert sha(candidate_raw)=="b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870"
    repaired=json.loads(gzip.decompress(candidate_raw))
    w=np.asarray(parent["network"]["w1"],float);wr=np.asarray(repaired["network"]["w1"],float)
    assert w.shape==wr.shape==(48,85) and np.all(wr[:,3]==0.)
    assert np.array_equal(np.delete(w,3,axis=1).view(np.uint64),np.delete(wr,3,axis=1).view(np.uint64))
    assert parent["network"]["b1"]==repaired["network"]["b1"]
    base=copy.deepcopy(parent);base["network"]["w1"]=wr.tolist()
    onlyB=copy.deepcopy(base);onlyB["network"]["w2"][3]=repaired["network"]["w2"][3];onlyB["network"]["b2"][3]=repaired["network"]["b2"][3]
    onlyQ=copy.deepcopy(base)
    for j in range(3):onlyQ["network"]["w2"][j]=repaired["network"]["w2"][j];onlyQ["network"]["b2"][j]=repaired["network"]["b2"][j]
    rawdelta=Path("/tmp/wsp77_fresh128_recovery/frozen_arm_deltas.npz").read_bytes()
    assert sha(rawdelta)=="af2f391a79734d43307cd229e7c1820a5c1176fa34b9ed32e6e98fbe16f9e711"
    with np.load(io.BytesIO(rawdelta),allow_pickle=False) as z:deltas={k:z[k].copy() for k in ("exact_raw","projected_gradient")}
    theta=np.c_[np.asarray(parent["network"]["w2"],float),np.asarray(parent["network"]["b2"],float)]
    models={"parent":parent,"repair_full":repaired,"charge_zero":base,"charge_zero_plus_new_belief":onlyB,"charge_zero_plus_new_q":onlyQ}
    expected={"exact_raw":"e90f6277565b3a31f3936f155f99dca795c4a5866630b17b5a710a68245b599e",
              "projected_gradient":"65e6e01054c063ddb3f4da23e229057b05c53cd3a3a86cfd47e698ec1b7be088"}
    for source_name,arm in (("exact_raw","prior_frozen_exact"),("projected_gradient","prior_frozen_gradient")):
        d=deltas[source_name];assert d.shape==(4,49) and np.isfinite(d).all()
        t=theta+d;m=copy.deepcopy(parent);m["network"]["w2"]=t[:,:48].tolist();m["network"]["b2"]=t[:,48].tolist()
        assert sha(canonical(m))==expected[source_name]
        models[arm]=m
    meta={}
    for arm,m in models.items():
        assert canonical({k:v for k,v in m.items() if k!="network"})==canonical({k:v for k,v in parent.items() if k!="network"})
        assert m["core"]==parent["core"]
        p=inputs/"models"/(arm+".json.gz")
        if arm=="parent":ident=cp(source/"private/fit_53_A.json.gz",p)
        elif arm=="repair_full":ident=cp(candidate_path,p)
        else:ident=save(p,m,True)
        words={};d2=F(0)
        for key in ("w1","b1","w2","b2"):
            a=np.asarray(m["network"][key],float);b=np.asarray(parent["network"][key],float)
            assert a.shape==b.shape and np.isfinite(a).all()
            words[key]=int(np.count_nonzero(a.view(np.uint64)!=b.view(np.uint64)))
            d2+=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(a.ravel(),b.ravel())),F(0))
        meta[arm]={**ident,"path":str(p.relative_to(ROOT)),"canonical_sha256":sha(canonical(m)),"changed_words":words,"neural_delta_norm":float(d2)**.5,"exact_neural_delta_squared":str(d2),"core_unchanged":True}
    c=source/"SIGNATURES.jsonl";append=BASE/"final/Fit53_Fresh64_Exposure_Appendix_20261217.private.jsonl"
    assert sha(c.read_bytes())=="cf63a58f54d34e75135f43472273f3770c1fcbd4b31c74078acb55e15990ad11"
    assert sha(append.read_bytes())=="30d2d03a938866cc241f3404fb7c48d8b76a7e8dadf37e5987f701a4b0f967da"
    old=sigrows(c);new=sigrows(append)
    assert len(set(old))==3376 and len(set(new))==64 and not (set(old)&set(new))
    known=sorted(set(old)|set(new));assert len(known)==3440
    p=inputs/"exposure";p.mkdir();cp(c,p/"original_catalogue.jsonl");cp(append,p/"fresh64_appendix.jsonl")
    with (p/"known_signatures.jsonl").open("xb") as f:f.write(b"".join(canonical(s)+b"\n" for s in known))
    cp("/tmp/wsp77_fresh128_recovery/frozen_arm_deltas.npz",inputs/"reference/frozen_arm_deltas.npz")
    cp("/tmp/wsp77_fresh128_recovery/FROZEN_REFERENCE_RECOVERY.json",inputs/"reference/FROZEN_REFERENCE_RECOVERY.json")
    cp(BASE/"fresh_public/CANDIDATES_FROZEN.json",inputs/"reference/PRIOR_CANDIDATES_FROZEN.json")
    for name in ("derive_support.py","VERIFICATION.json","SUPPORT_AND_SAMPLING_NOTE_ZH.md"):
        cp(Path("/tmp/wsp77-holdout-support-review-20261217")/name,ROOT/"support"/name)
    rows=[]
    for p in sorted(inputs.rglob("*")):
        if p.is_file():b=p.read_bytes();rows.append({"path":str(p.relative_to(ROOT)),"bytes":len(b),"sha256":sha(b)})
    receipt={"schema":"fresh128-fixed-arms-input-preparation-v1","utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "arms":meta,"known_signatures":3440,"new_entropy_draws":0,"actor_calls":0,"worlds_generated":0,
        "prior_test_results_read":False,"scope":"Deterministic ablations and exact prior-reference recovery only; no candidate fitting or model evaluation",
        "module_scope":"B/Q ablations share charge-zero W1. Full-minus-B-minus-Q-plus-W1 is the BxQ interaction on that background."}
    save(ROOT/"ARMS_PREPARED.json",receipt);save(ROOT/"INPUT_MANIFEST.json",{"schema":"fresh128-input-manifest-v1","files":rows})
    print(json.dumps({"arms":{k:{"sha256":v["sha256"],"canonical_sha256":v["canonical_sha256"]} for k,v in meta.items()},"inputs":len(rows),"input_bytes":sum(x["bytes"] for x in rows),"new_entropy":0}))
if __name__=="__main__":main()

