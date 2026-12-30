"""Check primary and secondary locks, cross-arm deltas and calibration. Local only."""
from hashlib import sha256
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_state import audit as A
from dialogue_state.audit import need

PINS={
    "SECOND_DECISIONS": "a2547b6392e82c2fd15f038b99443e50e8263c994dde59c6025b2aebb062393b",
    "SECOND_LOCK": "55e55601ea91585ff6294c9b5925201d2350c7beec236debc37b24aee247fb7b",
    "SECOND_RESULTS": "b742bb5485f19f79dd3dc3f346f3d4c402e95655c64959e43da99ba68edb4f21"
}


def read(name):
    p=(ROOT/(name+'.json')).read_bytes()
    need(sha256(p).hexdigest()==PINS[name])
    obj=json.loads(p)
    need(not obj['executed'] and obj['authority']=='DENY_ALL')
    return obj


def run():
    A.run()
    for fn,h in {
        'inspect_history.py':'5ef23dc57806e186c7dcf6553b57099a978006a4dcda10188c666cce97dc6f5c',
        'counterfactual.py':'a97741773eecaa3b5d4116ee7a009fdbba12cb1402418592f2fc8d786739236d',
        'COUNTERFACTUAL.json':'308dac2bba432525066274ad01ecac013041fdb7eb4d231a2d0b01b321175903'
    }.items():
        need(sha256((ROOT/fn).read_bytes()).hexdigest()==h)
    lock=read('SECOND_LOCK')
    need(lock['original']==A.PIN['LOCK'] and lock['results']==A.PIN['RESULTS'])
    need(lock['decisions']==A.PIN['DECISIONS'])
    for k,h in lock['sha256'].items():
        need(sha256((ROOT/k).read_bytes()).hexdigest()==h)
    for name,tag in [('START','LOCK'),('START_SECOND','SECOND_LOCK')]:
        v=json.loads((ROOT/(name+'.json')).read_bytes())
        need(v['digest']==(A.PIN|PINS)[tag])
    d=read('SECOND_DECISIONS')
    r=read('SECOND_RESULTS')
    need(d['lock']==r['lock']==PINS['SECOND_LOCK'])
    need(r['decisions']==PINS['SECOND_DECISIONS'])
    prior=A.read('RESULTS')['panels']
    need(set(r['panels'])==set(prior)==set(d['panels'])|{'all'})
    need(r['provenance']['counts']['n']==474)
    for group,rows in r['panels'].items():
        z=prior[group]
        sizes=z['sizes']
        base=rows['by']['base']
        need(base['exact']==z['arms']['edited']['full_exact'])
        need(base['bad']==z['arms']['edited']['full_wrong'])
        need(base['squared']==z['calibration']['brier_x10000'])
        need(base['absolute']==z['calibration']['absolute_x100'])
        if group!='all':
            need(sizes['n']==d['panels'][group]['n'])
        for mode,v in rows['by'].items():
            need(v['exact']+v['bad']==v['full_ready']<=v['full_routed']<=sizes['full'])
            need(v.get('right',0)+v.get('wrong',0)+v.get('miss',0)==4*sizes['full'])
            for k in ('outside','partial'):
                need(v.get(k+'_ready',0)<=v.get(k+'_routed',0)<=sizes.get(k,0))
            for idx,metric in [('full_exact','exact'),('full_bad','bad'),
                    ('outside_ready','outside_ready'),('outside_route','outside_routed')]:
                need(v.get(metric,0)==base.get(metric,0)+v.get(idx+'_gain',0)-v.get(idx+'_loss',0))
            bins=rows['bins'][mode]
            need(v.get('right',0)==sum(t['hits'] for t in bins.values()))
            need(v.get('right',0)+v.get('wrong',0)==sum(t['n'] for t in bins.values()))
            need(v['squared']==sum(t['hits']*(100-int(p))**2+(t['n']-t['hits'])*int(p)**2 for p,t in bins.items()))
            need(v['absolute']==sum(abs(100*t['hits']-int(p)*t['n']) for p,t in bins.items()))
            for quality in ('right','wrong'):
                need(v.get(quality,0)==sum(t.get(quality,0) for t in rows['fields'][mode].values()))
        print('review',group,rows['by']['revised']['exact'],rows['by']['revised']['bad'])
    for mode,z in r['panels']['all']['by'].items():
        fields=set(z)-{'absolute'}
        for k in fields:
            need(z[k]==sum(r['panels'][n]['by'][mode].get(k,0) for n in d['panels']))


if __name__=='__main__':
    run()
