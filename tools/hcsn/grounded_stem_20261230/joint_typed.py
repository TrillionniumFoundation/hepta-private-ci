"""Commutation test for joint readout patches. All edits run in RAM only."""
from hashlib import sha256
from pathlib import Path
import sys,json
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
import joint_select as s
from joint_fields import unpack77,encode,emit77,load_vm
from dogo_physical import installable
import late_optic as late

TYPED='e092512482e367e93e789d0ddfe8c863694fc28306e50d33d4d863012b2c0430'

def install(child,old,new):
    changed=old!=new
    h.need(np.array_equal(child.writable[changed],old[changed]),'patch context')
    child.writable[changed]=new[changed]

def run(root,vm,original,typed,dest):
    bank,slices,prior=s.assemble(root,original)
    reference=bank.digest()
    act=bank.actions()
    _,_,parent_latent=h.read(bank)
    raw=np.fromfile(typed,dtype=np.int8)
    h.need(sha256(raw.tobytes()).hexdigest()==TYPED,'source')
    old=unpack77(np.fromfile(original,dtype=np.int8))
    new=unpack77(raw)
    h.need(np.array_equal(old[old!=0],new[old!=0]) and (old!=new).sum()==315,'relations')
    field=prior.copy()
    field[:,:27]=encode(new)
    data=h.frozen('progress_select_counts.json')
    policy=h.frozen('progress_select_first.json')
    logs=h.frozen('joint_select.json')['modes']['rollback']
    phases=[prior]
    for p in range(3):
        t=phases[-1].copy()
        for name,slot in slices.items():
            trial=policy[name]['modes']['rollback'][p]
            sample=data[name]['windows'][p]
            source=np.array(sample['rollback'],np.int64)
            h.need(np.array_equal(t[slot,27:32],installable(source)[1]),'counts')
            if trial['pass']:
                d=trial['decision']
                added=np.array(sample['train'],np.int64)
                for i in range(32):
                    if d['mask']&(1<<(i//4)):
                        source[i]=source[i]*d['rate']//2+added[i]
            t[slot,27:32]=installable(source)[1]
        phases.append(t)
    n=int((field!=prior).sum())
    h.need(not any(np.any((p!=prior)&(field!=prior)) for p in phases),'overlap')
    a=h.fork(bank)
    b=h.fork(bank)
    install(a,prior,field)
    field_pin=a.digest()
    read,log=load_vm(vm)
    def get(x,expected):
        got,e,y=s.read(x,slices,expected,act)
        decoded=np.array([read(i,r[:27].tolist()) for i,r in enumerate(got,1)],np.int64)
        h.need(np.array_equal(decoded,new),'HIA')
        return got,e,y,decoded
    base,ea,field_latent,observed=get(a,field)
    states=[field_pin]
    for i,(p,q) in enumerate(zip(phases[:-1],phases[1:],strict=True)):
        install(a,p,q)
        install(b,p,q)
        h.need(b.digest()==logs[i]['final'],'unextended checkpoint')
        states.append(a.digest())
    before=b.digest()
    _,_,progress_latent=h.read(b)
    install(b,prior,field)
    h.need(a.digest()==b.digest()==states[-1] and bank.digest()==reference,'diamond')
    both=field.copy()
    both[:,27:32]=phases[-1][:,27:32]
    result,eb,latent,current=get(b,both)
    h.need(np.array_equal(current,observed),'reordered')
    drift=dict(old=late.bits(parent_latent[:,34:],latent[:,34:]),
               knowledge=late.bits(field_latent[:,2:29],latent[:,2:29]),
               progress=late.bits(progress_latent[:,29:34],latent[:,29:34]))
    h.need(not any(drift.values()),'coupling')
    same=(old==new).all(axis=1)
    abst=late.bits(parent_latent[same,2:29],field_latent[same,2:29])
    # Wrong target versions must not be patched a second time.
    try:
        install(b,prior,field)
    except ValueError as exc:
        h.need(str(exc)=='patch context','unexpected failure')
    else:
        raise AssertionError('duplicate accepted')
    install(b,field,prior)
    h.need(b.digest()==before,'remove knowledge')
    for p,q in zip(phases[-1:0:-1],phases[-2::-1],strict=True):
        install(a,p,q)
    h.need(a.digest()==field_pin and bank.digest()==reference,'remove feedback')
    install(a,field,prior)
    h.need(a.digest()==reference,'complete rollback')
    back=emit77(current)
    h.need(sha256(back.tobytes()).hexdigest()==TYPED,'new relation bytes')
    with dest.open('xb') as f:
        f.write(back.tobytes())
    return dict(source=reference,states=states,opposite=before,updates=n,relations=315,
          changed_addresses=int((~same).sum()),same_row_drift=abst,drift=drift,errors=[ea,eb],
          log=log,act=act,read=TYPED,numpy=np.__version__,device_actions=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
