"""Post-hoc attribution only. Never used to certify the frozen editor."""
from pathlib import Path
import json,sys
import numpy as np
from . import peer_editor as p, peer_eval as r, massive_cell as m, massive_eval as e
from .scale_replay import require


def transitions(a,b,y):
    state=lambda x:np.where(x<0,0,np.where(x==y,2,1))
    return np.bincount(state(a)*3+state(b),minlength=9).reshape(3,3).tolist()


def single(rows,y,peer,v,mask):
    z,base,_=p.signals(rows,v["baseline"])
    _,post,_=p.signals(rows,v["audited"])
    group=mask.reshape(-1,4).all(axis=1)
    def score(w):
        return dict(total=e.tally(y[mask],w[mask]),
                    joint=int((group&(w==y).reshape(-1,4).all(axis=1)).sum()))
    changed=mask&(base!=post)
    has=(peer>=0)
    return dict(n=int(mask.sum()),groups=int(group.sum()),start=score(base),end=score(post),
             flow=transitions(base[mask],post[mask],y[mask]),
             no_peer=transitions(base[changed&~has],post[changed&~has],y[changed&~has]),
             with_peer=transitions(base[changed&has],post[changed&has],y[changed&has]),
             wrong_to_different_wrong=int((changed&(base>=0)&(base!=y)&(post>=0)&(post!=y)).sum()),
             no_event=int((mask&np.array([not x for x in rows])).sum()))


def run(development,held):
    plan=json.loads((m.HERE/"peer_plan.json").read_bytes())
    prior=json.loads((m.HERE/"peer_results.json").read_bytes())
    v=dict(r.versions(m.content()[1],plan))
    findings={}
    for label,file,read in [("development",development,e.inputs),("reserved",held,r.inputs)]:
        ids,rows,truth=p.corpus(file,read)
        y=p.gold(truth)
        _,base,peer=p.signals(rows,v["baseline"])
        _,post,_=p.signals(rows,v["audited"])
        check=prior[label]
        for k,a in (("baseline",base),("audited",post)):
            require(m.c.fingerprint(a)==check["seal"][k]["predictions"],"output mismatch")
        out=dict(all=single(rows,y,peer,v,np.ones(len(y),bool)))
        if label=="reserved":
            mask=np.ones((len(ids),4),bool)
            for j,k in enumerate(m.LANG):
                past={m.normalize(k,s) for s in e.inputs(development,k)[1]}
                mask[:,j]=[m.normalize(k,s) not in past for s in read(file,k)[1]]
                require(int((~mask[:,j]).sum())==prior["normalized_overlap"][k],"dup")
            out["new_groups"]=single(rows,y,peer,v,np.repeat(mask.all(axis=1),4))
        findings[label]=out
    return findings


if __name__=="__main__":
    print(json.dumps(run(*(Path(a) for a in sys.argv[1:])),sort_keys=True))
