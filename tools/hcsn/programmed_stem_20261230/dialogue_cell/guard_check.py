"""Offline guard receipt checks and exact aggregate equality to the frozen full arm."""
from hashlib import sha256
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PINS={
    'GUARD_LOCK':'8188d525d3dbc27f709c1d9a6c5dcf2d5202d4eed25a4efcc66ddd8c3bb92cc9',
    'GUARD_STRESS':'761db255fc61494b72dcf3dc6ddc515f2033f9e9aa9496aab5f35b695ffe55b0',
    'GUARD_DECISIONS':'b832465de79795b419b49f5e11c76f6b0180360258efe07207dd21d40f8fe33a',
    'GUARD_RESULTS':'3c95fd1b9a882b3a41b99c91f26b043aa3bedbf20698a633bd9f2f75b4352179',
    'RESULTS':'be7bb4e3af79c29fbaa8b76d5ca2059c751389d5b9077cbaded66e796eca7df7'
}


def require(test):
    if not test:
        raise ValueError('inconsistent guard receipt')


def read(name):
    raw=(ROOT/(name+'.json')).read_bytes()
    require(sha256(raw).hexdigest()==PINS[name])
    d=json.loads(raw)
    require(d['authority']=='DENY_ALL')
    if name!='GUARD_LOCK':
        require(d['executed'] is False)
    return d


def run():
    lock=read('GUARD_LOCK')
    for k,h in lock['sha256'].items():
        require(sha256((ROOT/k).read_bytes()).hexdigest()==h)
    synthetic=read('GUARD_STRESS')['modes']
    for mode,v in synthetic.items():
        require(v['cancel_then_reply']==32)
        if mode in ('guard','owner_only'):
            require(v['conflict_accepted']==0 and v['unanchored_fill']==0)
    d,r=read('GUARD_DECISIONS'),read('GUARD_RESULTS')
    require(d['lock']==r['lock']==PINS['GUARD_LOCK'])
    require(r['decisions']==PINS['GUARD_DECISIONS'])
    prior=read('RESULTS')['panels']
    require(set(prior)==set(d['panels'])==set(r['panels']))
    for name,p in sorted(r['panels'].items()):
        n=p['n']
        old=prior[name]
        require(n==d['panels'][name]['n']==old['n'])
        if not n:
            continue
        require(p['counts']==old['counts'])
        require(n==sum(v['n'] for v in p['groups'].values()))
        a=p['counts'].get('supported',0)
        b=p['counts'].get('outside',0)
        require(a+b==n)
        base=p['by']['full']
        for k,v in base.items():
            if k in ('missed','wrong','correct','false','exact_explicit','time_exact','exact_empty') or k.startswith('phase_'):
                require(old['by']['full'].get(k,0)==v)
        for mode,v in p['by'].items():
            require(v['correct']==base['correct']+v['gain']-v['loss'])
            require(v['wrong']+v['missed']+v['correct']==a)
            require(0<=v['false']==base['false']+v['new_false']-v['fixed_false']<=b)
            require(0<=v['time_exact']<=p['counts']['time'])
            require(v['exact_explicit']==base['exact_explicit']+v.get('joint_gain',0)-v.get('joint_loss',0))
            require(v['exact_explicit']<=p['counts']['explicit'])
            require(v['exact_explicit']+v['exact_empty']<=v['correct'])
            require(sum(x for k,x in v.items() if k.startswith('phase_'))==n)
            if mode in ('full','guard'):
                for suffix in ('correct','false'):
                    require(sum(q.get(mode+'_'+suffix,0) for q in p['groups'].values())==v[suffix])
        q=p['by']['guard']
        print(name,n,q['correct'],q['false'],q['exact_explicit'])


if __name__=='__main__':
    run()
