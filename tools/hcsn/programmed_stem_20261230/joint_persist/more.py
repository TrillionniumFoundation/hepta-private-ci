from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

"""Prespecified larger algebraic panel. No extra selection, and no Stem.step count."""
from trial import (np,load,model,tasks,need,sha,compact,read,support,margin,choices,REP,FAM,
   judge,readback,bases,check_lock,save,evidence,passes)
from scipy.special import betaincinv
import math,time

def paired(d):
    # d is the accuracy difference averaged over the two mirrors.
    # A point mass at +1/2 need not be rounded to a win.
    n=len(d)
    need(np.isin(d,[-1.,-.5,0.,.5,1.]).all())
    # Bonferroni over 4 admissions, 6 tasks, 4 one-sided binomial bounds per task.
    eps=.05/(4*6*4)
    value=0.;components=[]
    for t in (.5,1.):
        repair=int((d>=t).sum());loss=int((d<=-t).sum())
        lower=float(betaincinv(repair,n-repair+1,eps)) if repair else 0.
        upper=float(betaincinv(loss+1,n-loss,1-eps)) if loss<n else 1.
        value+=(lower-upper)/2
        components.append([repair,lower,loss,upper])
    return dict(lower=float(value),components=components,individual_error=eps)

def summary(y,scores,index):
    n=len(y)//2
    need(np.array_equal(y[::2],-y[1::2]))
    draws=np.random.default_rng(16000000+index).integers(n,size=(2000,n))
    out={}
    for k,v in scores.items():
        need(np.isfinite(v).all())
        reference=("ewma" if k.startswith("ewma_") else "hcsn")+"_fast"
        prior=np.where(scores[reference]>0,1,-1)==y
        now=np.where(v>0,1,-1)==y
        d=(now.astype("i1")-prior).reshape(n,2).mean(axis=1)
        mu=float(d.mean());radius=math.sqrt(2*math.log(40)/n)
        boot=np.quantile(d[draws].mean(axis=1),[.025,.975])
        row=dict(ref=reference,pairs=n,accuracy=float(now.mean()),correct=int(now.sum()),
            delta=mu,loss=int((prior&~now).sum()),repair=int((~prior&now).sum()),
            both=int((prior&now).sum()),neither=int((~prior&~now).sum()),
            zeros=int((v==0).sum()),bootstrap=boot.tolist(),
            hoeffding=[max(-1.,mu-radius),min(1.,mu+radius)])
        if k.endswith("_selected"):row["simultaneous"]=paired(d)
        out[k]=row
    return out

def algebraic_batch(cells,fields,selected,tokens):
    h,e=compact(cells,tokens)
    prob=evidence(fields,tokens)
    scores=dict(last=tokens[:,-1].copy(),majority=tokens.sum(axis=1))
    for rep,u in zip(REP,[h,e]):
        # With these cores a zero query reads 6*w*(b0-b1) for the margin.
        factor=float(cells["fast"].core["blocks.0.out.weight"][2,0])*6 if rep=="hcsn" else 1.
        scores[rep+"_fast"]=u[:,0]*factor
        scores[rep+"_slow"]=u[:,2]*factor
        m=model.features(u)
        for key in ("prior",*choices("fixed"),*choices("adaptive")):
            scores[rep+"_"+key]=margin(fields,rep,m,prob,key)
        for family in FAM:
            k=rep+"_"+family
            key=selected[k]["selected"]
            scores[k+"_selected"]=scores[rep+"_"+key]
            if family=="adaptive":
                active=np.zeros(len(u),bool) if key=="prior" else support(fields,rep,m,prob,int(key[1:]))
                need(np.array_equal(scores[k+"_selected"][~active],scores[rep+"_prior"][~active]))
                scores[rep+"_majority_gate"]=np.where(active,scores["majority"],scores[rep+"_prior"])
                scores[rep+"_active"]=active.astype('u1')
        need(np.array_equal(scores[rep+"_prior"]>0,scores[rep+"_fast"]>0))
    return h,e,prob,scores

def run(directory):
    check_lock()
    seal=readback(directory)
    base=bases(seal["commit"])["more"]
    report=json.loads((directory/"REPORT.json").read_bytes())
    hold=json.loads((directory/"HELDOUT.json").read_bytes())
    cal=json.loads((directory/"CALIBRATION.json").read_bytes())
    need(sha((directory/"HELDOUT.json").read_bytes())==report["heldout"])
    need(sha((directory/"CALIBRATION.json").read_bytes())==seal["calibration"])
    need(sha((directory/"SELECTION.json").read_bytes())==report["selection"])
    need(hold["compact_exact"] and cal["compact_exact"],"compact equality failed")
    cells=load()
    fields=read(cells,(directory/"FIELDS.json").read_bytes())
    dest=directory/"more"
    dest.mkdir(mode=0o700,exist_ok=False)
    n=4096;agg={};digests={};counts={}
    begin=time.perf_counter()
    for j,s in enumerate(tasks.HELDOUT_SCENARIOS):
        x=np.empty((2*n,s.length),dtype='i1');y=np.empty(len(x),dtype='i1')
        ids=np.empty(len(x),dtype='i8')
        inputs_hashes=np.empty(len(x),dtype='S64')
        for i in range(n):
            seed=base+100000*j+i
            for side,m in enumerate([1,-1]):
                observation,truth=tasks.episode(s,seed,m)
                row=2*i+side
                x[row]=observation[:,0];y[row]=truth[-1]
                ids[row]=2*seed+side
                inputs_hashes[row]=tasks.input_hash(observation).encode("ascii")
        need(np.array_equal(x[::2],-x[1::2]))
        h,e,prob,scores=algebraic_batch(cells,fields,seal["selection"],x)
        flags={k:scores.pop(k) for k in tuple(scores) if k.endswith("_active")}
        path=dest/(s.name+".npz")
        with path.open("xb") as f:
            np.savez_compressed(f,obs=x,id=ids,label=y,input_sha=inputs_hashes,h=h,e=e,belief=prob,**scores,**flags)
        counts[s.name]={k:int(v.sum()) for k,v in flags.items()}
        digests[s.name]=sha(path.read_bytes())
        agg[s.name]=summary(y,scores,j)
        print(s.name,agg[s.name]["hcsn_adaptive_selected"]["delta"],flush=True)
    admission=judge(seal["selection"],agg)
    for k,v in admission.items():
        limits=[agg[s.name][k+"_selected"]["simultaneous"]["lower"] for s in tasks.HELDOUT_SCENARIOS]
        v["lower"]=limits
        v["bounds_cross_budgets"]=passes(v["selected"],limits)
    full=dict(commit=seal["commit"],selection=report["selection"],rows=digests,episodes=12*n,
            pairs=6*n,stem_calls=0,active=counts,results=agg,admission=admission,
            runtime_s=time.perf_counter()-begin)
    save(directory/"MORE.json",full)
    print(admission,full["runtime_s"])

if __name__=="__main__":run(Path(sys.argv[1]))
