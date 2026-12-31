from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

"""Recompute finite R2-style counts and cross-check a different likelihood implementation."""
import base64,gzip,zlib
from trial import need,sha,save,np,check_lock,tasks,REP,choices,FAM,passes
from contract import load,model,compact
from more import paired

def direct(tokens):
    # Unnormalized HMM masses, no task-conditioned inputs.
    p=np.array([10,13,13,13])/16
    q=np.array([0,1,9,18])/64
    right=left=np.full((len(tokens),4),.5)
    for x in tokens.T:
        chance=np.where(x[:,None]>0,p,1-p)
        right,left=chance*((1-q)*right+q*left),(1-chance)*((1-q)*left+q*right)
    total=left+right
    return total[:,0]/np.max(total[:,1:],axis=1)

def score(y,old,new):
    before=np.where(old>0,1,-1)==y
    after=np.where(new>0,1,-1)==y
    return [int(after.sum()),int((~before&after).sum()),int((before&~after).sum())]

def rows(out,split,s,report):
    if split!="more":
        path=out/(split+".jsonl.gz")
        need(sha(path.read_bytes())==report["rows"])
        with gzip.open(path,"rt") as f:records=[z for z in map(json.loads,f) if z["scene"]==s.name]
        x=np.array([[1 if d=="+" else -1 for d in row["obs"]] for row in records],dtype="i1")
        y=np.array([row["target"] for row in records],dtype="i1")
        ids=np.array([row["id"] for row in records])
        feat={k:np.array([row["features"][k] for row in records]) for k in REP}
        values={k:np.array([row["scores"][k] for row in records]) for k in records[0]["scores"]}
    else:
        path=out/"more"/(s.name+".npz")
        need(sha(path.read_bytes())==report["rows"][s.name])
        with np.load(path,allow_pickle=False) as arr:
            x,y,ids=arr["obs"],arr["label"],arr["id"]
            feat={k:model.features(arr[n]) for k,n in zip(REP,("h","e"))}
            values={k:arr[k] for k in report["results"][s.name]}
    return x,y,ids,feat,values

def ablate(x,y,values,features,table,selected,rep):
    fast=values[rep+"_fast"]
    prior=values[rep+"_prior"]
    key=selected[rep+"_adaptive"]["selected"]
    threshold=float(key[1:]) if key!="prior" else np.inf
    ratio=direct(x)
    active=(ratio>threshold)&(abs(prior)<=.25)
    alternative=-features[rep][:,3]
    pred=values[rep+"_adaptive_selected"]
    need(np.array_equal(np.where(active,alternative,prior)>0,pred>0),"direct sign")
    need(np.array_equal(prior[~active],pred[~active]),"immutable complement")
    # Roll the extra columns back to zero by restoring the stored prior.
    rollback=features[rep]@table[rep+"_prior"].astype("f8").T
    rollback=rollback[:,1]-rollback[:,0]
    need(np.array_equal(rollback,prior))
    return dict(active=int(active.sum()),off_support_changed=int((pred[~active]!=prior[~active]).sum()),
         min_ratio_gap=float(abs(ratio-threshold).min()) if np.isfinite(threshold) else None,
         direct_closure=score(y,fast,np.where(active,alternative,prior)),
         confidence_only=score(y,fast,np.where(abs(prior)<=.25,alternative,prior)),
         likelihood_only=score(y,fast,np.where(ratio>threshold,alternative,prior)),
         majority_gate=score(y,fast,np.where(active,x.sum(axis=1),prior)),
         unconditional_slow=score(y,fast,alternative),rollback=score(y,fast,rollback))

def review(out):
    check_lock()
    bundle={name:json.loads((out/(name+".json")).read_text()) for name in
            ("REPORT","SELECTION","CALIBRATION","HELDOUT","MORE")}
    report=bundle["REPORT"]
    choice=bundle["SELECTION"]
    seen=set();proof={};detail={}
    wr=json.loads((out/"FIELDS.json").read_bytes())
    table={k:np.frombuffer(base64.b64decode(d["f32le"]),"<f4").reshape(d["shape"]) for k,d in wr["fields"].items()}
    need(sha((out/"SELECTION.json").read_bytes())==report["selection"])
    need(sha((out/"FIELDS.json").read_bytes())==choice["fields"])
    need((out/"FIELDS.json").read_bytes()==(D/"FIELDS.json").read_bytes())
    calls=report["cold"]["calls"]
    for split,name,n in (("cal","CALIBRATION",64),("hold","HELDOUT",128),("more","MORE",4096)):
        result=bundle[name]
        calls+=result.get("calls",0)
        data=proof[split]={}
        for j,s in enumerate(tasks.BASE_SCENARIOS if split=="cal" else tasks.HELDOUT_SCENARIOS):
            x,y,ids,feat,values=rows(out,split,s,result)
            start=choice["bases"][split]+100000*j
            need(np.array_equal(ids,np.arange(2*start,2*start+2*n)))
            need(not seen.intersection(ids))
            seen.update(ids)
            need(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
            types=result["results"][s.name]
            need(set(values)==set(types))
            for k,row in types.items():
                new,ref=values[k],values[row["ref"]]
                need(score(y,ref,new)==[row["correct"],row["repair"],row["loss"]])
                need(row["delta"]==(row["repair"]-row["loss"])/(2*n))
                if split=="more" and k.endswith("_selected"):
                    diff=((np.where(new>0,1,-1)==y).astype("i1")-(np.where(ref>0,1,-1)==y))
                    need(paired(diff.reshape(n,2).mean(axis=1))==row["simultaneous"])
            if split=="cal":continue
            check=data[s.name]={}
            for rep in REP:
                check[rep]=ablate(x,y,values,feat,table,choice["selection"],rep)
                for family in FAM:
                    title=rep+"_"+family
                    key=choice["selection"][title]["selected"]
                    need(np.array_equal(values[title+"_selected"],values[rep+"_"+key]))
                    if split=="hold":need(not values[title+"_erase_both"].any())
            check["different_hcsn_ewma"]=int(((values["hcsn_adaptive_selected"]>0)!=(values["ewma_adaptive_selected"]>0)).sum())
        if split!="cal":detail[split]=result["admission"]
    need(report["calls"]==calls==301956)
    for title,record in choice["selection"].items():
        rep,family=title.split("_")
        viable=[]
        for k in choices(family):
            delta=[bundle["CALIBRATION"]["results"][s.name][rep+"_"+k]["delta"] for s in tasks.BASE_SCENARIOS]
            need(delta==record["changes"][k])
            if delta[0]>=.05 and delta[1]>=-.02 and delta[2]>=-.02:
                viable.append((delta[0],min(delta[1:]),int(k[1:])*(1 if family=="adaptive" else -1),k))
        need(record["selected"]==(max(viable)[-1] if viable else "prior"))
        for section in detail.values():
            r=section[title];need(r["pass_all"]==passes(record["selected"],r["changes"]))
    packed=json.dumps(bundle,allow_nan=False,sort_keys=True,separators=(",",":")).encode()
    compressed=base64.b64encode(zlib.compress(packed,9))+b"\n"
    return dict(commit=choice["commit"],selection=report["selection"],calls=calls,episodes=len(seen),
        aggregate_sha=sha(packed),admission=detail,checks=proof),compressed

if __name__=="__main__":
    proof,data=review(Path(sys.argv[1]))
    print(json.dumps(dict(audit=proof,aggregate=data.decode()),allow_nan=False,sort_keys=True))
