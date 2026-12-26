"""Separate prediction and settlement for the T-only sparse surgery."""
from reference import *
from score import sealed
from split_extension import score_strata
def validate():
    s=sealed();q=get('dual_seal.json')
    assert q['old']==sha(O/'seal.json') and q['weights']==sha(O/'dual_weights.npz')
    assert q['script']==sha(D/'dual.py') and q['protocol']==sha(D/'dual_protocol.json')
    return q
def forecast(panels=ALL,reader=read,prefix='dual_'):
    q=validate()
    with np.load(O/'dual_weights.npz',allow_pickle=False)as doc:
        W={n:{a[len(n)+2:]:doc[a]for a in doc if a.startswith(n+'__')}for n in q['arms']}
    pred={}
    for k in panels:
        x=reader(k)
        if panels==ALL:x=encode(x,parent(),mids(x)[0])
        tab=np.stack([forward(x,w)[0]for w in W.values()])
        assert np.array_equal(tab,np.stack([evaluate(x,w)[0]for w in W.values()]))
        pred[k+'_table']=tab;pred[k+'_acts']=walk(x,tab)
    np.savez_compressed(O/(prefix+'frozen.npz'),**pred)
    return sha(O/(prefix+'frozen.npz'))
def settle(digest,panels=ALL,reader=read,payout=payments,prefix='dual_'):
    q=validate();assert digest==sha(O/(prefix+'frozen.npz'))
    doc=np.load(O/(prefix+'frozen.npz'),allow_pickle=False)
    rows=[];stress=[];daily=[]
    for k in panels:
        x=reader(k);a=doc[k+'_acts']
        if panels==ALL:x.fresh=np.ones(x.hr,bool)
        r,s,v=score_strata(x,payout(x),a,np.empty((0,len(x.time))),q['arms'],{})
        keep=lambda rec:[z for z in rec if panels!=ALL or z['stratum']=='all']
        rows+=keep(r);stress+=keep(s);daily+=keep(v)
    save(prefix+'panel.csv',rows);save(prefix+'stress.csv',stress);save(prefix+'daily.csv',daily)
if __name__=='__main__':
    digest=forecast()
    js('dual_material.json',dict(predictions=digest,fit=sha(O/'dual_seal.json')))
    settle(digest)
