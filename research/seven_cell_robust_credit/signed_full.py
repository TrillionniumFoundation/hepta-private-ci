"""Check all 384,000 decisions against the independent integer reference before the host pilot."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from signed_learn import Learner,Training,record,UNIT
from signed_panel import rows,TIME,reference,scale,check,digest,HERE

LOCK="05d9b7178fa88555191d2e61cb910e0fb0a2a0f3d36f2355ef26895bd2036f17"


def run(api,repo):
    lock=HERE/"signed_panel.json"
    check(digest(lock)==LOCK,"panel")
    expected=json.loads(lock.read_bytes())
    check(digest(HERE/"signed_panel.py")==expected["source"],"independent reference")
    trace=sha256()
    checkpoints=sha256()
    kinds=Counter()
    impact=Counter()
    for i,(past,future) in enumerate(zip(rows(repo,"Train"),rows(repo,"Test"),strict=True),1):
        x=past[-16:]+future
        den=scale(x)
        def charge(e):
            return min(1024,(1024*(e*e))//den)
        model=Training(api,i)
        actions=[]
        net=[]
        for j,t in enumerate(TIME):
            paid=model.route==3
            output=api.action(x[t-1],struct.pack("<q",x[t]) if paid else None)
            old=charge(x[t+1]-x[t-1])
            actual=charge(x[t+1]-output)
            score=api.receipt(old,actual,model.route,8*paid)
            actions.append(int(paid))
            net.append(score)
            model.advance(record(i,j,model.route,score*UNIT,model.summary()["head"]))
        category,original,gains,_,_=reference(x)
        check(actions==original and net==gains and model.route is None,"reference")
        check(model.version==(model.mask if sum(net[4:8])>0 else 0),"selected readout")
        kinds[category]+=1
        impact[model.mask,category]+=1
        trace.update(struct.pack("<I16B16h",i,*actions,*net))
        checkpoints.update(bytes.fromhex(model.summary()["head"]))
    check(i==24000 and trace.hexdigest()==expected["all_trace"],"trace")
    return dict(subjects=i,positions=i*16,versions=len(set(v for v,k in impact)),trace=trace.hexdigest(),
                witnesses=checkpoints.hexdigest(),source=digest(Path(__file__)),core=digest(HERE/"signed_learn.py"),
                counts=dict(kinds),calls=dict(api.calls),plan=LOCK,simulated=True)


if __name__=="__main__":
    old,q,k,repo=map(Path,sys.argv[1:])
    api=Learner(old,q,k)
    try:
        print(json.dumps(run(api,repo),sort_keys=True,indent=2))
    finally:
        api.close()
