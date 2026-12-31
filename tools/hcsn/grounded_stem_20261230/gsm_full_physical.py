"""Replay the ordered 39 edits on the 24-block 0.1B branch. No training rows or test labels."""
from hashlib import sha256
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import compose_physical as c
from compose_physical import r,need,SOURCE
import gsm_hia as g
import gsm_exec

def run(path,trial):
    meta=json.loads((HERE/'gsm_seal.json').read_bytes())
    expected=meta['trial']['sha256']
    need(sha256(trial.read_bytes()).hexdigest()==expected,'sealed prediction')
    base,act=r.bind(path)
    field,bounds=c.carve(base)
    need(bounds['hot']>11.9 and bounds['cold']<-25.9 and bounds['old']<-25.9 and
         bounds['minimum']>.00035 and bounds['ratio']<.1,'layout')
    current,err=c.install(field,g.payload('init'))
    parent,m0=c.read(current)
    first=current.digest()
    jobs=g.writes()
    trace=sha256()
    changed=set()
    for r0,s,old,new in jobs:
        current=c.patch(current,r0,s,old,new)
        changed.add((r0,s))
        trace.update(current.w[c.KEY][c.FIELD].tobytes())
    data,m1=c.read(current)
    need(data==g.payload(),'complete replay')
    one,err1=c.install(field,data)
    final=current.digest()
    need(final==one.digest() and final!=first,'independent install')
    check=gsm_exec.replay(trial,weights=data,parent=parent)
    groups=c.domain(base)
    protection=c.digest(base,groups)
    need(current.actions()==act and c.digest(current,groups)==protection,'child interference')
    for r0,s,old,new in reversed(jobs):
        current=c.patch(current,r0,s,new,old)
    need(current.digest()==first and current.actions()==act and
         c.digest(current,groups)==protection,'parent inverse')
    need(base.digest()==r.PIN,'original')
    SOURCE.check()
    return dict(parent=first,child=final,base=r.PIN,journal=len(jobs),touched=len(changed),
        net=sum(a!=b for u,v in zip(data,parent) for a,b in zip(u,v)),readback_trace=trace.hexdigest(),
        max_final_error=max(m0,m1,err,err1),inverse=current.digest(),protected=protection,
        requests=sum(map(len,groups)),steps=check,device_actions=0)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
