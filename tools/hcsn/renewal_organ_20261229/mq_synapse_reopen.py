"""Reopen the role weights, challenge stale release and compare model identities."""
from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_synapse_load as load
import mq_synapse_model as physical
from mq_synapse_model import torch,check,np,digest,fingerprint,syn,Stem,score

@torch.inference_mode()
def check_loaded(src,official,data,size,patch,masks,weights,report):
    tic=time.monotonic()
    m=json.loads(report.read_bytes())
    obj=Stem(src,official/size,size,patch)
    obj.switch(True)
    base=fingerprint(obj.model,obj.manifest)
    check(base==m['old'],'base mismatch')
    release=load.apply(obj,weights)
    try:load.apply(obj,weights)
    except ValueError:pass
    else:raise ValueError('double edit')
    expected=fingerprint(obj.model,obj.manifest)
    check(expected==m['role'],'load mismatch')
    target=obj.model.blocks[0].gate.bias[368]
    current=target.clone()
    target.fill_(1.)
    try:release()
    except ValueError:pass
    else:raise ValueError('stale restore')
    target.copy_(current)
    check(fingerprint(obj.model,obj.manifest)==expected,'touch on rejection')
    a=json.loads(masks.read_bytes())[::33]
    v=score(obj,torch.from_numpy(syn.seq(a)))
    check((np.rint(v)==syn.ideal(a)).all(),'inference')
    release()
    check(fingerprint(obj.model,obj.manifest)==base,'restore')
    try:release()
    except ValueError:pass
    else:raise ValueError('duplicate release')
    next_release=load.apply(obj,weights)
    try:release()
    except ValueError:pass
    else:raise ValueError('retired closure undid a new generation')
    check(fingerprint(obj.model,obj.manifest)==expected,'inactive ticket')
    next_release()
    obj.switch(False)
    return dict(size=size,rows=digest(weights.read_bytes()),program=digest(Path(__file__).read_bytes()),
        loader=digest(Path(load.__file__).read_bytes()),role=expected,base=base,recovered=True,
        stale_and_duplicate_rejected=True,previous_generation_rejected=True,schedules=len(v),errors=0,seconds=time.monotonic()-tic)
if __name__=='__main__':
    src,official,data,size,patch,masks,weights,report=sys.argv[1:]
    print(json.dumps(check_loaded(Path(src),Path(official),Path(data),size,Path(patch),
        Path(masks),Path(weights),Path(report)),sort_keys=True,indent=1))
