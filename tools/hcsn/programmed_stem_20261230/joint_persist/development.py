from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

"""Old R2 splits only. Full generated examples remain outside the public report."""
from contract import load,np,compact,model,tasks,sha,need,equilibrium
from fields import read,margin,choices,REP,evidence,support
from trial import episode
from itertools import product

def dev():
    cells=load()
    fields=read(cells,(D/"FIELDS.json").read_bytes())
    sections={}
    witness=None
    for split,(base,n) in tasks.SPLITS.items():
        rows=sections[split]={}
        for j,s in enumerate(tasks.HELDOUT_SCENARIOS if split=="heldout" else tasks.BASE_SCENARIOS):
            pairs=[tasks.episode(s,base+100000*j+i,mirror) for i in range(n) for mirror in (1,-1)]
            obs=np.stack([x[:,0] for x,y in pairs])
            y=np.array([t[-1] for x,t in pairs])
            belief=evidence(fields,obs)
            lookup=compact(cells,obs)
            row=rows[s.name]={}
            for rep,u in zip(REP,lookup):
                m=model.features(u)
                previous=np.where(u[:,0]>0,1,-1)==y
                if split=="heldout":
                    published=json.loads((D/"R2.json").read_text())["previous_heldout"]
                    need(published[s.name][rep+"_fast"][0]==previous.sum(),"published score")
                perf=row[rep]={"baseline":int(previous.sum()),"episodes":len(y)}
                for code in (*choices("fixed"),*choices("adaptive")):
                    v=margin(fields,rep,m,belief,code)
                    now=np.where(v>0,1,-1)==y
                    perf[code]=dict(correct=int(now.sum()),loss=int((previous&~now).sum()),
                                    repair=int((~previous&now).sum()))
                    if rep=="hcsn" and code=="s2" and split=="train" and j==0 and witness is None:
                        i=int(np.flatnonzero(previous!=now)[0])
                        x=pairs[i][0]
                        score,r,actual=episode(cells,fields,x)
                        need(np.array_equal(r["hcsn"],m[i]) and np.array_equal(actual[0],belief[i]))
                        need(score["hcsn_s2"]*score["hcsn_fast"]<0)
                        witness=dict(split="R2-training",scenario=s.name,seed=base+i//2,
                          mirror=1-2*(i%2),input=tasks.input_hash(x),fast=score["hcsn_fast"],
                          prior=score["hcsn_prior"],switched=score["hcsn_s2"],calls=r["core_calls"],
                          slow_ready=float(m[i,3]),masses=belief[i].sum(axis=1).tolist())
    return dict(data=sections,counterexample=witness)
if __name__=="__main__": print(json.dumps(dev(),sort_keys=True,separators=(",",":"),allow_nan=False))
