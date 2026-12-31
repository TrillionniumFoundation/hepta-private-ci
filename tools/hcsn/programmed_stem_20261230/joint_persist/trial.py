from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

"""Strict R2 front-end. Persist fields and selection before drawing held-out inputs."""
from contract import np,load,model,tasks,need,sha,compact
from fields import REP,T,choices,margin,read,start,observe,support,pick,passes,evidence
import time,subprocess,gzip,re,math
from collections import defaultdict

LOCK="3f7d1605fc9f87802a5cf3840c9646990fef79a983f685f396e9c5b1aa44e8bb"
FAM=("fixed","adaptive")
def check_lock():
    raw=(D/"LOCK.sha256").read_bytes()
    need(sha(raw)==LOCK,"protocol identity")
    for line in raw.decode().splitlines():
        digest,name=line.split()
        need(sha((D/name).read_bytes())==digest,name)
def bases(pin):
    need(re.fullmatch("[0-9a-f]{40}",pin),"commit")
    b=100000000+10000000*int(pin[:6],16)
    return dict(cal=b,hold=b+1000000,more=b+2000000)
def raw(obj):
    return (json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode()
def save(dst,data):
    b=raw(data) if not isinstance(data,bytes) else data
    with dst.open("xb") as f:f.write(b)
    need(dst.read_bytes()==b)
    return sha(b)
def readback(dst):
    seal=json.loads((dst/"SELECTION.json").read_text())
    need(sha((dst/"FIELDS.json").read_bytes())==seal["fields"])
    need((dst/"FIELDS.json").read_bytes()==(D/"FIELDS.json").read_bytes())
    return seal

def reduce_rows(records,index,split):
    y=np.asarray([r["target"] for r in records])
    n=len(records)//2
    need((y[::2]==-y[1::2]).all() and len(y)%2==0,"paired truth")
    for a,b in zip(records[::2],records[1::2]):
        need(a["seed"]==b["seed"] and a["id"]+1==b["id"],"mirror")
    scores={name:np.array([r["scores"][name] for r in records]) for name in records[0]["scores"]}
    draws=np.random.default_rng(16000000+index).integers(n,size=(2000,n))
    out={}
    for name,v in scores.items():
        need(np.isfinite(v).all())
        rep="ewma" if name.startswith("ewma_") else "hcsn"
        ref=rep+"_fast"
        if "_erase_" in name or "_without_" in name:ref=name.split("_erase_")[0].split("_without_")[0]+"_selected"
        prev=np.where(scores[ref]>0,1,-1)==y
        now=np.where(v>0,1,-1)==y
        gain=(now.astype("i1")-prev).reshape(n,2).mean(axis=1)
        delta=float(gain.mean())
        boot=gain[draws].mean(axis=1)
        radius=math.sqrt(2*math.log(40)/n)
        out[name]=dict(ref=ref,pairs=n,correct=int(now.sum()),accuracy=float(now.mean()),
            delta=delta,loss=int((prev&~now).sum()),repair=int((~prev&now).sum()),
            zeros=int((v==0).sum()),both=int((prev&now).sum()),neither=int((~prev&~now).sum()),
            bootstrap=np.quantile(boot,[.025,.975]).tolist(),hoeffding=[max(-1.,delta-radius),min(1.,delta+radius)],
            symmetry=float(abs(v[::2]+v[1::2]).max()))
    return out

def choose(results):
    selected={}
    for rep in REP:
        for family in FAM:
            ds={k:[results[s.name][rep+"_"+k]["delta"] for s in tasks.BASE_SCENARIOS] for k in choices(family)}
            selected[rep+"_"+family]=dict(selected=pick(family,ds),changes=ds)
    return selected

def judge(selected,report):
    out={}
    for title,rec in selected.items():
        changes=[report[s.name][title+"_selected"]["delta"] for s in tasks.HELDOUT_SCENARIOS]
        out[title]=dict(selected=rec["selected"],changes=changes,pass_all=passes(rec["selected"],changes))
    return out

def episode(cells,fields,inputs,selection=None):
    # Only the numeric observations enter the predictors. Calibration labels
    # and episode descriptors do not enter this function.
    bank=model.ObservationBank(cells)
    state=start(1)
    for x in inputs:
        bank.observe(x)
        state=observe(fields,state,x[:1])
    r=bank.terminal(ablate=selection is not None)
    scores=dict(r["baselines"])
    for rep in REP:
        m=r[rep][None,:]
        for key in ("prior",*choices("fixed"),*choices("adaptive")):
            scores[rep+"_"+key]=float(margin(fields,rep,m,state,key)[0])
        need((scores[rep+"_prior"]>0)==(scores[rep+"_fast"]>0),"signed prior")
        if selection is None:continue
        for family in FAM:
            name=rep+"_"+family
            key=selection[name]["selected"]
            chosen=scores[rep+"_"+key]
            scores[name+"_selected"]=chosen
            for mode,indices in (("fast",[0,1]),("slow",[2,3]),("both",[0,1,2,3])):
                if rep=="hcsn":
                    ab=r["ablations"]["erase_"+mode][None,:]
                else:
                    t=m[0,:4].copy();t[indices]=0
                    ab=model.features(t)[None,:]
                scores[name+"_erase_"+mode]=float(margin(fields,rep,ab,state,key)[0])
            need(scores[name+"_erase_both"]==0.,"cleared state")
            if family=="adaptive":
                active=key.startswith("s") and bool(support(fields,rep,m,state,int(key[1:]))[0])
                scores[name+"_without_likelihood"]=float(margin(fields,rep,m,start(1),key)[0])
                need(scores[name+"_without_likelihood"]==scores[rep+"_prior"])
                if not active:need(chosen==scores[rep+"_prior"],"off-support drift")
                scores[rep+"_majority_gate"]=scores["majority"] if active else scores[rep+"_prior"]
                scores[rep+"_slow_ready"]=float(-m[0,3])
    return scores,r,state

def evaluate(pin,split,cells,fields,out,selected=None):
    seed0=bases(pin)[split]
    held=split=="hold";need(held==(selected is not None))
    n=128 if held else 64
    scenarios=tasks.HELDOUT_SCENARIOS if held else tasks.BASE_SCENARIOS
    calls=0;approx=0.;summary={};ids=set();matches=True
    dest=out/(split+".jsonl.gz")
    with dest.open("xb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0,compresslevel=3) as stream:
        for j,s in enumerate(scenarios):
            records=[];seq=[]
            for pair in range(n):
                seed=seed0+100000*j+pair
                for mirror in (1,-1):
                    inputs,truth=tasks.episode(s,seed,mirror)
                    scores,r,state=episode(cells,fields,inputs,selected)
                    scores["known_process_bayes"]=tasks.known_process_score(inputs[:,0],s)
                    calls+=r["core_calls"];idx=2*seed+int(mirror<0)
                    need(idx not in ids)
                    ids.add(idx)
                    record=dict(scene=s.name,pair=pair,mirror=mirror,seed=seed,id=idx,
                       input_sha256=tasks.input_hash(inputs),obs="".join("+" if v>0 else "-" for v in inputs[:,0]),
                       latent="".join("+" if v>0 else "-" for v in truth),target=int(truth[-1]),
                       core_calls=r["core_calls"],scores=scores,belief=state[0].tolist(),
                       features={k:r[k].tolist() for k in REP},erased={k:v.tolist() for k,v in r["ablations"].items()})
                    records.append(record);seq.append(inputs[:,0].copy())
                    stream.write(raw(record))
            seq=np.asarray(seq)
            projected=compact(cells,seq)
            for k,z in zip(REP,projected):
                seen=np.array([r["features"][k] for r in records])
                pred=model.features(z)
                approx=max(approx,float(abs(seen-pred).max()))
                same=np.array_equal(seen,pred)
                matches=matches and same
            matches=matches and np.array_equal(evidence(fields,seq),np.array([r["belief"] for r in records]))
            summary[s.name]=reduce_rows(records,j,split)
            print(split,s.name,calls,flush=True)
    need(calls==(251904 if held else 49920),"calls")
    return dict(split=split,episodes=len(ids),calls=calls,rows=sha(dest.read_bytes()),
                compact_exact=matches,max_diff=approx,results=summary)

def cold(out):
    import gzip
    seal=readback(out)
    cells=load()
    bank=read(cells,(out/"FIELDS.json").read_bytes())
    with gzip.open(out/"hold.jsonl.gz","rt") as f:row=json.loads(next(f))
    x,t=tasks.episode(tasks.HELDOUT_SCENARIOS[0],row["seed"],row["mirror"])
    need(tasks.input_hash(x)==row["input_sha256"])
    result,r,state=episode(cells,bank,x,seal["selection"])
    need(all(v==row["scores"][k] for k,v in result.items()),"cold result")
    print(json.dumps(dict(identical=True,score_count=len(result),calls=r["core_calls"])))

def run(pin,output):
    check_lock()
    cells=load()
    schedule=bases(pin)
    output.mkdir(parents=True,exist_ok=False,mode=0o700)
    field_digest=save(output/"FIELDS.json",(D/"FIELDS.json").read_bytes())
    fields=read(cells,(output/"FIELDS.json").read_bytes())
    begin=time.perf_counter()
    calibration=evaluate(pin,"cal",cells,fields,output)
    calsha=save(output/"CALIBRATION.json",calibration)
    decision=dict(commit=pin,lock=LOCK,bases=schedule,fields=field_digest,
                  calibration=calsha,selection=choose(calibration["results"]))
    before=save(output/"SELECTION.json",decision)
    frozen=readback(output);need(frozen==decision)
    print("frozen",before,{k:v["selected"] for k,v in frozen["selection"].items()},flush=True)
    fields=read(cells,(output/"FIELDS.json").read_bytes())
    hold=evaluate(pin,"hold",cells,fields,output,frozen["selection"])
    need(sha((output/"SELECTION.json").read_bytes())==before and readback(output)==frozen)
    hold["admission"]=judge(frozen["selection"],hold["results"])
    heldsha=save(output/"HELDOUT.json",hold)
    cmd=[sys.executable,"-IB",str(Path(__file__).resolve()),"--cold",str(output)]
    cross=json.loads(subprocess.check_output(cmd))
    report=dict(pin=pin,lock=LOCK,selection=before,heldout=heldsha,cold=cross,
           calls=calibration["calls"]+hold["calls"]+cross["calls"],elapsed_s=time.perf_counter()-begin)
    save(output/"REPORT.json",report)
    print(hold["admission"],hold["compact_exact"],report,flush=True)
if __name__=="__main__":
    check_lock()
    if sys.argv[1]=="--cold":cold(Path(sys.argv[2]))
    else:run(sys.argv[1],Path(sys.argv[2]))
