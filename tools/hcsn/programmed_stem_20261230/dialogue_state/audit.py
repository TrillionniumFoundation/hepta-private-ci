"""Pure local validation of the locked aggregates. Does not read dialogue data."""
import json
from hashlib import sha256
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PIN={
    "LOCK": "0b5f000656cc03ec8f00566c43df35e382e2253dd2a1f7785462ae299a40ac57",
    "DECISIONS": "aa4906ae933e34fc09dee03538e888b45c8790aaf5af7b779a5d0596a73a0f4f",
    "RESULTS": "1ff5ed1d41d07a1d2d67efa4202d5809db21e5bf7bfe4e1794514472250677c3",
    "PROFILE": "85bbde1aceb98f5456e851dcc9e122ff5a222f326c74ad9d6edcee1dc80efc6d",
    "TEST": "32f5f2e0848cc1ce82657629837382d1820e363c9249453945ab5886e50b4be8",
    "PROVENANCE": "2d75f961596b7f99c8e796c6bc9ce26078eb597cb97ab584b1e2d3c58305dc61"
}


def need(ok):
    if not ok:
        raise ValueError('evidence mismatch')


def read(k):
    x=(ROOT/(k+'.json')).read_bytes()
    need(sha256(x).hexdigest()==PIN[k])
    y=json.loads(x)
    need(y['authority']=='DENY_ALL' and y['executed'] is False)
    return y


def run():
    lock=read('LOCK')
    for h,v in lock['sha256'].items():
        need(sha256((ROOT/h).read_bytes()).hexdigest()==v)
    profile=read('PROFILE')
    need(lock['profile']==PIN['PROFILE'] and lock['previous']==profile['previous'])
    trace=read('PROVENANCE')
    need(trace['lock']==PIN['LOCK'] and trace['counts']['n']==474)
    for k,z in trace['fields'].items():
        need(sum(v for name,v in z.items() if name.startswith('evidence_'))==474)
        need(z.get('any_tokens',0)==profile['panels']['all']['fields'][k].get('visible',0))
    test=read('TEST')
    need(test['lock']==PIN['LOCK'] and test['invalid']==4 and test['equivalent']>=960)
    d=read('DECISIONS')
    r=read('RESULTS')
    need(d['lock']==r['lock']==PIN['LOCK'] and r['decisions']==PIN['DECISIONS'])
    panels=r['panels']
    need(set(panels)==set(d['panels'])|{'all'})
    expected={'n':14461,'full':474,'partial':340,'outside':13647}
    need(panels['all']['sizes']==expected)
    for name,q in panels.items():
        total=q['sizes']
        if name!='all':
            need(d['panels'][name]['n']==total['n'])
        n=total['full']
        main=q['arms']['edited']
        need(main==q['arms']['direct'])
        for mode,z in q['arms'].items():
            need(z['full_raw']<=z['full_surface']<=z['full_exact'])
            need(z['full_exact']+z['full_wrong']==z['full_ready'])
            need(z['full_ready']+z['full_missing']==n)
            need(sum(z['full_'+k+'_slots'] for k in ('correct','wrong','missing'))==n*4)
            for status in ('full','partial','outside'):
                need(z.get(status+'_ready',0)<=z.get(status+'_routed',0)<=total.get(status,0))
            for slot,t in q['fields'][mode].items():
                need(t.get('right',0)+t.get('wrong',0)+t.get('miss',0)==n)
                need(t.get('emitted',0)+t.get('miss',0)==n)
            for key,label in (('full_exact','full_exact'),('full_bad','full_wrong'),
                              ('outside_route','outside_routed'),('partial_ready','partial_ready')):
                a=q['pairs'][mode]
                need(main.get(label,0)==z.get(label,0)+a.get(key+'_added',0)-a.get(key+'_removed',0))
        cal=q['calibration']
        bins=cal['forecasts']
        count=sum(v['emitted'] for v in bins.values())
        need(count==cal['predictions']==n*4-main['full_missing_slots'])
        need(sum(v['right'] for v in bins.values())==main['full_correct_slots'])
        brier=sum(v['right']*(100-int(p))**2+(v['emitted']-v['right'])*int(p)**2 for p,v in bins.items())
        ece=sum(abs(v['right']*100-v['emitted']*int(p)) for p,v in bins.items())
        need((brier,ece)==(cal['brier_x10000'],cal['absolute_x100']))
        print(name,n,main['full_exact'],main['full_wrong'],main['full_missing'])
    for mode,z in panels['all']['arms'].items():
        for k,v in z.items():
            need(v==sum(panels[a]['arms'][mode].get(k,0) for a in d['panels']))


if __name__=='__main__':
    run()
