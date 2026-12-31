"""Recreate the sealed fixed8 child before any test observations; attach an ephemeral physical output."""
from pathlib import Path
from copy import copy
from hashlib import sha256
import json,sys,numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from timed_transfer import normal,model,clock,s,need,h,f,ZONE,bits,SOURCE
from redial_port import Port
from redial_link import rollout,digest

def run(path,archive):
    raw=(HERE/'redial_train.json').read_bytes()
    need(sha256(raw).hexdigest()=='c32c71c914f83db2875541def829586c722979b1caee50af65a4bd13ba4988f1','training')
    train=json.loads(raw)['train']
    counts=[[sum(t['full'][i][j] for t in train) for j in range(3)] for i in range(64)]
    need(sum(x[0] for x in counts)==49305,'positions')
    origin=model.bind(path)
    parent,_=clock.attach(origin)
    receipt=json.loads((HERE/'redial_physical.json').read_bytes())
    need(parent.digest()==receipt['parent'],'ancestor')
    child=copy(parent)
    child.w=dict(parent.w)
    child.w['blocks.0.out.weight']=f.matrix(parent).copy()
    start=f.read(parent)[0]
    patch=np.vstack([s.encode(counts),s.policy([[0,1,0,0]]*8)])
    writes=f.install(child,start,patch)
    pin=child.digest()
    need(pin==receipt['steps'][-1]['pin'],'same physical result')
    seen,err=f.read(child)
    need(np.array_equal(seen,patch),'patch')
    old,_,latent=h.read(parent)
    data,_,current=h.read(child)
    need(bits(latent,current)==0 and np.array_equal(old,data),'old service')
    field=normal(data)
    field[ZONE,:2]=seen
    choose,_=s.compile_vm(s.VM)
    arms,_=s.choose(choose,field,[[0]*4 for _ in range(8)])
    op,stats=s.compiled()
    d,values,_,_=s.predict(op,field,[[0]*3 for _ in range(64)],arms)
    need(arms==[1]*8 and np.array_equal(d,seen[:576]),'frozen')
    need(digest(values)==receipt['readout'],'base')
    port=Port(child)
    result=rollout(archive,values,port)
    audit=port.report()
    need(audit['edits']==audit['restored']==result['moved'] and not audit['denied'],'edits')
    need(audit['parent']==pin and audit['order_u32le']==result['order_u32le'],'identity')
    need(child.digest()==pin and f.install(child,patch,start)==writes,'undo')
    need(child.digest()==parent.digest()==receipt['parent'],'parent')
    SOURCE.check()
    return dict(parent=receipt['parent'],direct=writes,restored=writes,training_error=err,
                base_hia=stats,linked=result,port=audit)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
