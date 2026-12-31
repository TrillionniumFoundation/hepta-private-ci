from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

from head import *
from protocol import base,budget,estimate
from contract import tasks,compact
from fields import start,observe
import time

LOCK="95289609d1316842c10bf51d336388e492abbd715239d677433207acda902e9f"
def bind():
    check=(D/"LOCK.sha256").read_bytes()
    need(sha(check)==LOCK)
    for line in check.decode().splitlines():
        pin,name=line.split()
        need(sha((D/name).read_bytes())==pin)
def write(p,obj):
    raw=(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode()
    with p.open("xb") as f:f.write(raw)
    need(p.read_bytes()==raw)
    return sha(raw)
def sign_correct(values,y):return np.where(values>0,1,-1)==y

def compare(ref,v,y):
    previous,now=sign_correct(ref,y),sign_correct(v,y)
    d=(now.astype("i1")-previous).reshape(-1,2).mean(axis=1)
    return dict(correct=int(now.sum()),accuracy=float(now.mean()),delta=float(d.mean()),
         repair=int((now&~previous).sum()),loss=int((previous&~now).sum()),
         both=int((now&previous).sum()),neither=int((~now&~previous).sum()),
         changed=int(((ref>0)!=(v>0)).sum()),ties=int((v==0).sum()))

def execute_small(cells,fields,obs):
    bank=model.ObservationBank(cells)
    belief=start(1)
    for x in obs:
        bank.observe(x)
        belief=observe(fields,belief,x[:1])
    record=bank.terminal(ablate=False)
    return record,belief[0]

def sample(cells,fields,pin,j,part,dst):
    small=part=="small"
    scene=tasks.HELDOUT_SCENARIOS[j]
    size=128 if small else 8192
    n=2*size
    first=base(pin)+100000*j+(0 if small else 1000000)
    ids=np.arange(2*first,2*first+n)
    time0=time.perf_counter()
    xs=np.empty((n,scene.length),dtype="i1")
    y=np.empty(n,dtype="i1");input_ids=np.empty(n,dtype="S64")
    baseline={};records=[];beliefs=[];calls=0
    for i in range(size):
        for offset,direction in enumerate((1,-1)):
            obs,truth=tasks.episode(scene,first+i,direction)
            slot=2*i+offset
            xs[slot]=obs[:,0];y[slot]=truth[-1]
            input_ids[slot]=tasks.input_hash(obs).encode()
            if small:
                state,masses=execute_small(cells,fields,obs)
                calls+=state["core_calls"];records.append(state);beliefs.append(masses)
    need(np.array_equal(y[::2],-y[1::2]) and np.array_equal(xs[::2],-xs[1::2]))
    h,e=compact(cells,xs)
    features={k:model.features(z) for k,z in zip(REP,(h,e))}
    info=read_stream(fields,xs)
    if small:
        for name,u in features.items():
            actual=np.asarray([r[name] for r in records])
            need(np.array_equal(actual,u),name+" projection")
            features[name]=actual
        need(np.array_equal(evidence(fields,xs),np.array(beliefs)),"eight belief coordinates")
        need(np.array_equal(info["masses"],np.array(beliefs).sum(axis=2)))
        baseline={k:np.array([r["baselines"][k] for r in records]) for k in
                  ("hcsn_fast","ewma_fast","clock_gate","unknown_bayes","last","majority")}
    else:
        baseline["hcsn_fast"]=h[:,0]*6*float(cells["fast"].core["blocks.0.out.weight"][2,0])
        baseline["ewma_fast"]=e[:,0]
        baseline["last"]=xs[:,-1]
        baseline["majority"]=xs.sum(axis=1)
    packed=np.packbits(xs>0,axis=1,bitorder="little")
    restored=2*np.unpackbits(packed,axis=1,count=xs.shape[1],bitorder="little").astype("i1")-1
    remass=evidence(fields,restored).sum(axis=2)
    need(np.array_equal(remass,info["masses"]))
    alternative={**info,"exact":remass@fields["reduction"][:4].astype("f8")>=0}
    summary={};arrays=dict(ids=ids,x=xs,y=y,input_sha=input_ids,h=h,e=e,**baseline)
    for key,r in info.items():arrays["info_"+key]=r
    for rep in REP:
        scores,masks=decide(fields,rep,features[rep],info)
        masks["majority_gate"]=masks["exact"]
        scores["majority_gate"]=np.where(masks["exact"],baseline["majority"],scores["prior"])
        reread,replayed=decide(fields,rep,features[rep],alternative)
        scores["packed"]=reread["exact"]
        masks["packed"]=replayed["exact"]
        need(np.array_equal(scores["packed"],scores["exact"]))
        previous=baseline[rep+"_fast"]
        need(np.array_equal(previous>0,scores["prior"]>0))
        values=summary[rep]={}
        for name,v in scores.items():
            need(np.isfinite(v).all())
            obj=dict(vs_fast=compare(previous,v,y),vs_exact=compare(scores["exact"],v,y))
            if name in masks:
                g=masks[name];a=masks["exact"]
                obj["support"]=dict(active=int(g.sum()),new=int((g&~a).sum()),removed=int((a&~g).sum()))
                arrays[rep+"_support_"+name]=g
            arrays[rep+"_"+name]=v
            values[name]=obj
    pri=baseline["hcsn_fast"]
    diff=(sign_correct(arrays["hcsn_exact"],y).astype("i1")-sign_correct(pri,y)).reshape(-1,2).mean(axis=1)
    ci=estimate(diff)
    ci["hoeffding_radius"]=float(np.sqrt(2*np.log(40)/size))
    controls={k:compare(pri,v,y) for k,v in baseline.items()}
    file=dst/(scene.name+".npz")
    with file.open("xb") as f:np.savez_compressed(f,**arrays)
    return dict(scenario=scene.name,n=n,pairs=size,calls=calls,rows=sha(file.read_bytes()),
          methods=summary,ci=ci,controls=controls,elapsed=time.perf_counter()-time0,
          max_log_error=float(info["log_error"].max()),max_distance=int(info["qmax"]),
          guard_width=info["log_bound"],compact_checked=small)

def run(pin,dst,part):
    bind()
    need(part in ("small","main"))
    root=dst/part
    if part=="main":
        prior=json.loads((dst/"small.json").read_bytes())
        need(prior["pin"]==pin and prior["lock"]==LOCK and prior["calls"]==248832)
        need(all(r["compact_checked"] for r in prior["scenes"]))
    root.mkdir(parents=True,exist_ok=False,mode=0o700)
    cells=load();fields=consume(cells)
    rows=[]
    for j,s in enumerate(tasks.HELDOUT_SCENARIOS):
        r=sample(cells,fields,pin,j,part,root)
        rows.append(r)
        print(s.name,r["n"],r["calls"],round(r["elapsed"],3),flush=True)
    calls=sum(x["calls"] for x in rows)
    need(calls==(248832 if part=="small" else 0))
    statement={}
    for rep in REP:
        for m in rows[0]["methods"][rep]:
            delta=[x["methods"][rep][m]["vs_fast"]["delta"] for x in rows]
            statement[rep+"_"+m]=dict(delta=delta,finite_pass=budget(delta))
    primary=statement["hcsn_exact"]
    if part=="main":
        primary["bound"]=[x["ci"]["simultaneous_lower"] for x in rows]
        primary["statistical_pass"]=budget(primary["bound"])
    report=dict(lock=LOCK,pin=pin,part=part,first=base(pin)+(0 if part=="small" else 1000000),
          calls=calls,scenes=rows,statement=statement)
    print(part,write(dst/(part+".json"),report),primary,flush=True)
if __name__=="__main__":
    run(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
