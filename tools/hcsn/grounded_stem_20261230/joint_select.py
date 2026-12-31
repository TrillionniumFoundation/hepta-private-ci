"""Six generations of simultaneous domain edits. Parent/rollback chosen only after recording proposals."""
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
import late_optic as late
from progress_physical import restore
from joint_fields import encode,unpack77
from joint_physical import readcounts
from dogo_physical import installable
from dogo_native import exercise

def assemble(weights,field):
    raw=np.fromfile(field,dtype=np.int8)
    h.need(sha256(raw.tobytes()).hexdigest()==h.frozen('knowledge_physical.json')['source'],'field')
    base,t,z,act=restore(weights)
    del base,z
    data=h.frozen('progress_select_counts.json')
    layout=np.c_[encode(unpack77(raw)),np.zeros((1017,5),np.int64),t]
    slices={k:slice(176+96*i,272+96*i) for i,k in enumerate(sorted(data))}
    for k,s in slices.items():
        layout[s,27:32]=installable(data[k]['initial'])[1]
    bank=h.m.Bank(weights,h.SCALE,layout)
    h.need(bank.digest()==h.frozen('joint_physical.json')['full'] and bank.actions()==act,'mother')
    return bank,slices,layout

def read(child,slices,table,act):
    got,e,y=h.read(child)
    h.need(np.array_equal(got,table) and act==child.actions(),'physical')
    return got,e,y

def run(weights,field,vm):
    bank,slices,original=assemble(weights,field)
    parent=bank.digest()
    data=h.frozen('progress_select_counts.json')
    test=h.frozen('progress_select_first.json')
    act=bank.actions()
    _,_,old=read(bank,slices,original,act)
    out=dict(parent=parent,act=act,production_actions=0,numpy=np.__version__,modes={})
    for mode in ('rollback','root'):
        child=h.fork(bank)
        table=original.copy()
        records=[]
        for phase in range(3):
            start=child.digest()
            before=table.copy()
            edits={}
            for k,s in slices.items():
                witness=data[k]['windows'][phase]
                trial=test[k]['modes'][mode][phase]
                q=trial['decision']
                a=np.array(witness[mode],dtype=np.int64)
                h.need(np.array_equal(table[s,27:32],installable(a)[1]),'parent counts')
                b=np.array(witness['train'],dtype=np.int64)
                choice=a.copy()
                for i in range(32):
                    if q['mask']&(1<<(i//4)):
                        choice[i]=a[i]*q['rate']//2+b[i]
                planned=installable(choice)[1]
                dest=child.writable[s,27:32]
                mask=dest!=planned
                h.need(int(mask.sum())==q['changes'],'count')
                dest[mask]=planned[mask]
                table[s,27:32]=planned
                edits[k]=int(mask.sum())
            proposed=child.digest()
            got,e,y=read(child,slices,table,act)
            cross=late.bits(old[:,2:29],y[:,2:29])+late.bits(old[:,34:],y[:,34:])
            h.need(cross==0,'external rows')
            payload=dict(donor=got[160:176,32:44].tolist(),
               siblings={k:dict(counts=readcounts(got[s,27:32])) for k,s in slices.items()})
            proof=exercise(vm.resolve(),payload)
            h.need(proof['stats']['successes']==256 and proof['stats']['rejections']==11,'graph')
            # Revoke all, replay all, then revoke only proposals rejected by the frozen policy.
            delta=before!=table
            child.writable[delta]=before[delta]
            h.need(child.digest()==start and bank.digest()==parent,'undo')
            child.writable[delta]=table[delta]
            h.need(child.digest()==proposed,'redo')
            retained={}
            for k,s in slices.items():
                commit=mode=='root' or test[k]['modes'][mode][phase]['pass']
                if not commit:
                    a=before[s,27:32]
                    tile=child.writable[s,27:32]
                    mask=tile!=a
                    tile[mask]=a[mask]
                    table[s,27:32]=a
                retained[k]=edits[k] if commit else 0
            final=child.digest()
            _,e2,new=read(child,slices,table,act)
            drift=late.bits(old[:,2:29],new[:,2:29])+late.bits(old[:,34:],new[:,34:])
            h.need(drift==0,'restored protection')
            records.append(dict(start=start,proposal=proposed,final=final,edits=edits,retained=retained,
                drift=[cross,drift],errors=[e,e2],q32=proof['q32'],stats=proof['stats'],graph=proof['graph']))
        out['modes'][mode]=records
        h.need(bank.digest()==parent,'mother')
    return out

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
