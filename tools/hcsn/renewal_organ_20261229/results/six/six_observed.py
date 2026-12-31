"""Score the actual host-verified pixel reads. No new action is performed."""
import json,hashlib
import numpy as np
from six_score import load,verify,recover,metrics
from six_handoff import select
from six_judge import targets
from six_devscore import save
from six_seal import open_seal
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def grade(jobs,pins,seal,lock,src,fx,checks,logs,d):
    pred=open_seal(jobs,pins,seal,lock)
    full=np.vstack([pred[k]['hdiff4']for k in ('hold0','hold1')])
    actual=targets(src)[:,2:]
    ids=select(src)
    assert sha(fx/'fixtures.json')==checks['fixtures']
    info=json.loads((fx/'fixtures.json').read_bytes())
    assert info['lock']==lock and info['arm']=='hdiff4'
    assert hashlib.sha256(ids.tobytes()).hexdigest()==info['mobile_index']
    result={}
    for device in ['desktop','mobile']:
        sample=ids if device=='mobile' else np.arange(len(full))
        android=device=='mobile'
        p=fx/device
        for n in ('private.json','packet.bin','order.bin'):
            assert sha(p/n)==info[device][n.split('.')[0]]
        assert sha(logs[device])==checks[device]
        r=load([logs[device]])
        summary=verify(p,r,android)
        rows=recover(p,r,android)
        assert rows==full[sample].tolist()
        scores=metrics(rows,actual[sample].tolist())
        assert scores['answered']==summary['accepted']
        groups={}
        if android:
            for j,name in enumerate(['hold0_p','hold0_l','hold1_p','hold1_l']):
                sl=slice(8*j,8*j+8)
                groups[name]=metrics(rows[sl],actual[sample[sl]].tolist())
        result[device]=dict(summary=summary,metrics=scores,segments=groups)
    save(d,'observed.json',dict(arm='hdiff4',prediction_seal=lock,reports=result,inputs=checks))
