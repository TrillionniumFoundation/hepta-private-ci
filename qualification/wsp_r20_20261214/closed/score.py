"""Secondary downstream replay. Never estimates calibration from the new outcomes."""
import sys
import json
import hashlib
from pathlib import Path
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
HERE=Path(__file__).resolve().parent
for line in (HERE/'lock.sha256').read_text().splitlines():
    pin,name=line.split()
    if hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest()!=pin:raise ValueError('changed input')
sys.path[:0]=[str(HERE.parent/'chronology'),str(HERE.parent/'utility')]
import price_transfer as pt
from price_transfer import np
from scipy.special import softmax
import law,checked,replay

MODES=('v8','uncalibrated','no_q','both_off','symmetric')
def probabilities(d,z,mode):
    p=softmax(z.astype(float),axis=1)
    if mode in ('uncalibrated','both_off'):return p
    if mode=='symmetric':
        u=d['beta']+d['beta'][::-1]
        return p/8+u*(.875/u.sum())
    return d['beta']+d['alpha']*p

def actions(d,p,prob,mode):
    assert mode in MODES and (prob>0).all() and np.max(abs(prob.sum(1)-1))<1e-13
    v=d['V']*law.G if mode not in ('no_q','both_off') else d['V']*0.
    ix=p['ix']
    cost=p['cost']+.1
    table=np.zeros((len(p['t']),3),int)
    for b in (1,2):
        carry=v[ix%4,b-1]
        scores=[v[ix%4,b]]
        for s in (1,-1):
            u=(s*d['M'][None,:]-cost[:,None]+carry[:,None]).clip(-4,4)
            scores.append((prob*u).sum(1))
        table[ix,b]=np.array([0,1,-1])[np.stack(scores,1).argmax(1)]
    a=np.zeros(len(table),int)
    for j in range(len(a)):
        if j%4==0:b=2
        a[j]=table[j,b]
        b-=abs(a[j])
    # Alternative direct recurrence ignores unvisited table entries.
    for i in range(0,len(a),4):
        b=2
        for j in range(i,i+4):
            if not b or j not in ix:
                assert a[j]==0
                continue
            t=int(np.searchsorted(ix,j))
            vals=[]
            for sign in (1,-1):
                u=sum(w*max(-4,min(4,sign*m-cost[t]+v[j%4,b-1]))
                      for w,m in zip(prob[t],d['M']))
                vals.append(u)
            ref=[0,1,-1][np.argmax([v[j%4,b],*vals])]
            assert ref==a[j]
            b-=abs(ref)
    return table,a

def score(p,a):
    r=np.array([checked.settle(a,p['pay'],l,f) for l,f in replay.SC])
    complete=r[:,4]==0
    def passes(i):return int(np.sum(complete&(r[:,0]>0)&(r[:,i]>0)))
    return dict(cash=float(r[5,0]),day=float(r[5,1]),hour=float(r[5,3]),
          calls=int(r[5,5]),puts=int(r[5,6]),worst_gaps=int(r[:,4].max()),
          nominal_gaps=int(r[5,4]),min_cash=float(r[:,0].min()),
          min_day=float(r[:,1].min()),min_hour=float(r[:,3].min()),
          days=passes(1),hours=passes(3))

def measure(d,clock,p,y,pred,device):
    assert len(pred)==12 and 'source' in pred
    classes={}
    for name in ('uncalibrated','v8'):
        q={k:np.log(probabilities(d,z,name)) for k,z in pred.items()}
        classes[name]={t['arm']:{m:t[m] for m in ('known','pairs','hits','nll','pair_loss','flips_all')} for t in pt.metrics(clock,y,q)}
    results={}
    for mode in MODES:
        ref,orig=actions(d,p,probabilities(d,pred['source'],mode),mode)
        raw,act=actions(d,p,probabilities(d,device,mode),mode)
        assert np.array_equal(ref,raw) and np.array_equal(orig,act)
        keep_tab,keep=actions(d,p,probabilities(d,pred['keep8'],mode),mode)
        summary={}
        for k,z in pred.items():
            tbl,a=actions(d,p,probabilities(d,z,mode),mode)
            if mode in ('v8','no_q'):assert not (tbl==1).any()
            summary[k]=dict(changed_table=int((tbl!=ref).sum()),changed_slots=int((a!=orig).sum()),
                            vs_keep_table=int((tbl!=keep_tab).sum()),vs_keep_slots=int((a!=keep).sum()),**score(p,a))
        results[mode]=summary
    return dict(valid=len(y),slots=len(p['t']),classification=classes,control=results)

def main(ref,ticks,private):
    c,registry,factors=pt.freeze(ref)
    d=law.load(ref/'R13/control/sample.npz')
    paths={day:private/f'price20_{day}.npz' for day in (11,14)}
    receipt=private/'price20_receipt.json'
    assert pt.digest(receipt)==(HERE/'receipt.sha256').read_text().strip()
    pt.bind_forward(receipt,paths[11],paths[14],c)
    clocks={}
    for day,keys in [(11,'YWXZ'),(14,'YWXZA')]:
        rows,_=pt.raw_day(ticks,day,keys)
        if day==11:old=pt.source_check(ref,rows)
        with np.load(paths[day],allow_pickle=False) as cache:
            for clock,(p,anchors,y) in rows.items():
                pred,raw,error=pt.predict(cache,clock,p,anchors,c,factors)
                if day==11:
                    assert np.max(abs(old[clock]-raw))<1.e-4
                    pp=law.panel(d,clock)
                    indices=np.flatnonzero(np.isin(pp.t,p['t']))
                    tab,a=actions(d,p,probabilities(d,raw,'v8'),'v8')
                    assert np.array_equal(tab,pp.base[indices])
                    assert np.array_equal(a,law.decide(pp,indices,None,'v8'))
                else:
                    clocks[clock]=measure(d,clock,p,y,pred,raw)
    assert sum(t['valid'] for t in clocks.values())==121
    summary={}
    for mode in MODES:
        vals={}
        for arm in pred:
            stats=[t['control'][mode][arm] for t in clocks.values()]
            vals[arm]={k:sum(v[k] for v in stats) for k in ('changed_table','changed_slots','calls','puts','hours','days')}
            vals[arm].update(hour_all=all(v['hours']==12 for v in stats),day_all=all(v['days']==12 for v in stats))
        summary[mode]=vals
    return dict(receipt=pt.digest(receipt),old=83,new=121,clocks=clocks,summary=summary)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(main(*map(Path,sys.argv[1:])),separators=(',',':'),allow_nan=False))
