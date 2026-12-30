"""Isolated 0.1B position counter descendants. All counts come from adaptation prefixes."""
import sys,json
from pathlib import Path
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
import late_optic as late
from late_pred import encode

def installable(rows):
    z=np.asarray(rows)
    h.need(z.shape==(32,3) and z.dtype==np.int64,'int64 labels')
    n,x,y=z.T
    h.need(np.all(n>=x) and np.all(x>=y) and np.all(y>=0) and np.all(n<=65536)
           and sum(int(v) for v in n)<=65536,'nested')
    # Stored ordering b,c,j. Columns j are 0, 1-2, 3+ future user runs.
    counts=np.stack([n-x,x-y,y],1).reshape(8,4,3).transpose(1,0,2).reshape(96)
    return counts,np.stack([(counts//13**k)%13 for k in range(5)],1)

def run_progress(weights,frozen,prior,patch,pin,adapt):
    _,b=late.parents(weights,frozen)
    table=np.c_[np.zeros((1017,12),np.int64),b.writable.astype(np.int64)]
    table[160:176,:12]=encode(prior,patch)
    parent=h.m.Bank(weights,h.SCALE,table)
    h.need(parent.digest()==pin,'donor')
    expected=np.c_[np.zeros((1017,5),np.int64),table]
    base=h.m.Bank(weights,h.SCALE,expected)
    h.need(base.out.indices(1024)[0]==29 and base.cfg.layers==24,'partition')
    base_pin=base.digest()
    old=h.read(parent)[2]
    siblings={}
    for domain,rows in sorted(adapt.items()):
        child=h.fork(base)
        counts,encoded=installable(rows)
        child.writable[176:272,:5]=encoded
        expected[176:272,:5]=encoded
        got,err,y=h.read(child)
        h.need(np.array_equal(got,expected) and child.actions()==frozen['act'],'read or ACT')
        drift=late.bits(old[:,34:],y[:,34:])
        free=late.bits(old[:,:29],y[:,:29])
        fields=got[176:272,:5]
        recovered=fields@np.array([13**j for j in range(5)],np.int64)
        h.need(np.array_equal(recovered,counts),'recover')
        donor=got[160:176,5:17]
        state=dict(full=child.digest(),counts=recovered.tolist(),positions=int(counts.sum()),
                   changed=int(np.count_nonzero(encoded)),old_drift=drift,free_drift=free,error=err)
        if not siblings:
            saved=donor.tolist()
            isolated=late.measure(parent,child,slice(29,34),slice(183,279),child.writable[:,:5])
        else:
            h.need(donor.tolist()==saved,'shared prior')
        child.writable[176:272,:5]=0
        h.need(child.digest()==base_pin and base.digest()==base_pin,'rollback')
        siblings[domain]=state
    h.need(parent.digest()==pin,'parent drift')
    return dict(logical=list(expected.shape),numpy=np.__version__,prior=pin,reserved=base_pin,
                donor=saved,first=isolated,siblings=siblings,act=frozen['act'],device_actions=0)

if __name__=='__main__':
    src=h.frozen("lifetime_results.json")
    donor=h.frozen("late_pred.json")["writes"][1]["raw"]
    adapt={k:v['train']['state']['position'] for k,v in h.frozen("dogo_first.json").items()}
    out=run_progress(Path(sys.argv[1]),late.source(),src['prior'],src['patch'],donor,adapt)
    print(json.dumps(out,sort_keys=True))
