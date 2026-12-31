"""Replay the frozen half-life experiment physically. Does not admit edits."""
import json,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
from dogo_physical import installable
from late_pred import encode
import late_optic as late

def restore(weights):
    frozen=late.source()
    _,b=late.parents(weights,frozen)
    src=h.frozen('lifetime_results.json')
    table=np.c_[np.zeros((1017,12),np.int64),b.writable.astype(np.int64)]
    table[160:176,:12]=encode(src['prior'],src['patch'])
    del b,_
    donor=h.m.Bank(weights,h.SCALE,table)
    h.need(donor.digest()==h.frozen('late_pred.json')['writes'][1]['raw'],'donor')
    old=h.read(donor)[2]
    del donor
    base=h.m.Bank(weights,h.SCALE,np.c_[np.zeros((1017,5),np.int64),table])
    h.need(base.digest()==h.frozen('dogo_physical.json')['reserved'],'blank')
    return base,table,old,frozen['act']

def replay(weights):
    source=h.frozen('dogo_first.json')
    feedback=h.frozen('dogo_scores.json')['domains']
    initial=h.frozen('dogo_physical.json')['siblings']
    steps=h.frozen('progress_first.json')
    base,protected,hidden,act=restore(weights)
    blank=base.digest()
    report=dict(numpy=np.__version__,parent=blank,windows={},act=act,device_actions=0,production_writes=0)
    total=0
    for k in sorted(steps):
        child=h.fork(base)
        v=np.array(source[k]['train']['state']['position'],np.int64)
        f=np.array(feedback[k]['by'],np.int64)
        tile=child.writable[176:272,:5]
        tile[:]=installable(v)[1]
        before=child.digest()
        h.need(before==initial[k]['full'],'original')
        records=[]
        for window in steps[k]['outcomes']:
            control=window['arms']['half']
            v=v//2+f
            f=np.array(window['actual'],np.int64)
            counts,planned=installable(v)
            mask=tile!=planned
            previous=tile[mask].copy()
            edits=int(mask.sum())
            h.need(edits==control['changed'],'number changed')
            total+=edits
            tile[mask]=planned[mask]
            after=child.digest()
            got,err,y=h.read(child)
            h.need(np.array_equal(got[:,5:],protected) and child.actions()==act,'non-owner')
            h.need(not got[:176,:5].any() and not got[272:,:5].any(),'unused')
            observed=got[176:272,:5]
            decoded=observed@np.array([13**j for j in range(5)],np.int64)
            h.need(np.array_equal(counts,decoded),'counters')
            digits=sha256(json.dumps(observed.ravel().tolist(),separators=(',',':')).encode()).hexdigest()
            h.need(digits==control['physicalDigits'],'frozen v8')
            drift=late.bits(hidden[:,34:],y[:,34:])
            free=late.bits(hidden[:,:29],y[:,:29])
            h.need(drift==0,'protected F32')
            tile[mask]=previous
            h.need(child.digest()==before and base.digest()==blank,'undo')
            tile[mask]=planned[mask]
            h.need(child.digest()==after,'replay')
            records.append(dict(parent=before,child=after,digits=digits,edits=edits,error=err,
                old_drift=drift,free_drift=free,frozen_pass=control['commit']))
            before=after
        report['windows'][k]=records
    h.need(total==1784 and base.digest()==blank,'final')
    report['total']=total
    return report

if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1])),sort_keys=True))
