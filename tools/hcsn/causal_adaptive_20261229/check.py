"""Offline verification of all four-cell transitions and paired computations."""
import json
import hashlib
from math import comb
import numpy as np
from adapt import HERE,checked,report,check,digest,PRIORITIES,METHODS


def inspect(folder,authors):
    source=folder/'results'
    result=json.loads((source/'report.json').read_bytes())
    check(result['authors']==authors,'source order')
    panel={}
    initial=digest(np.zeros((7,1025),dtype='<f4'))
    for key in authors:
        run=json.loads((source/(key+'.json')).read_bytes())
        check(len(run)==4,'episodes')
        panel[key]=run
        for m in PRIORITIES:
            expected=initial
            for i,epoch in enumerate(run):
                rec=epoch[m]
                check(rec['outer']==expected,'weight handoff')
                check(set(rec['methods'])==set(METHODS),'controls')
                if i==0:
                    check(len({x['matrix'] for x in rec['methods'].values()})==1,'initial controls')
                if i<3:
                    u=rec['update']
                    check(u['after']!=expected and 0<u['keys']<=1024 and
                          0<=u['leak']<.0001 and 0<=u['error']<.0001,'outer write')
                    expected=u['after']
                else:
                    check(rec['update'] is None,'last write')
                check(abs(rec['methods']['local']['nll']-rec['direct'])<.0002 and
                      all(v['nll']>0 and 0<=v['error']<.0001 for v in rec['methods'].values()),'inner')
    totals=report(panel)
    check(totals==result['summary'],'recomputed report')
    for m in PRIORITIES:
        for control in ('coarse','reset','bayes','last'):
            pairs=[x[-1][m]['methods'] for x in panel.values()]
            xs=[p['local']['nll']-p[control]['nll'] for p in pairs]
            omit=[np.mean(xs[:j]+xs[j+1:]) for j in range(len(xs))]
            r=totals[m]['comparisons'][control]
            check(np.allclose(r['omit'],[min(omit),max(omit)],rtol=0,atol=1e-12),'leave one out')
            n=sum(abs(x)>1e-10 for x in xs)
            wins=sum(x<-1e-10 for x in xs)
            p=sum(comb(n,j) for j in range(n+1) if comb(n,j)<=comb(n,wins))/2**n
            check(wins==r['win'] and p==r['p'],'exact sign')
    return panel,totals


if __name__=='__main__':
    _,r=inspect(HERE,[b['id'] for b in checked()])
    print(json.dumps(dict(primary=r['M1']['primary'],secondary=r['M1']['secondary'],
                          outer=r['outer'],inner=r['inner'])))
