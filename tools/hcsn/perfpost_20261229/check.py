"""Recompute the three page settings and check the rational resource frontier."""
from fractions import Fraction as Q
from pathlib import Path
from statistics import mean
import json,sys
from scenarios import prior,DEN

def check(ok):
    if not ok:raise ValueError('component or boundary check failed')
def audit(repo,folder):
    record=json.loads((folder/'scenarios.json').read_bytes())
    check(record==prior(repo))
    for arm in record['arms'].values():
        for block,col in [('before',1),('after',2)]:
            points=[(Q(a),Q(b)) for a,b in arm['profiles'][block]['corners']]
            check(len(points)>=2 and points[0][0]==0 and points[-1][1]==0)
            for a,b in points:
                check(0<=a<=1 and 0<=b<=1)
                use=[r[col]*a+r[3-col]*b for r in arm['records']]
                check(max(use)==DEN)
            for (a,b),(c,d) in zip(points,points[1:]):
                check(a<c and b>d and any(r[col]*(a+c)+r[3-col]*(b+d)==2*DEN for r in arm['records']))
            for case in arm['profiles'][block]['cases']:
                f=Q(case['kept_fraction'])
                low,k=max(((r[3-col]-DEN+r[col]*f)/r[3-col],-r[0]) for r in arm['records'])
                check(-k==case['tightest_slot'] and (low>1)==case['impossible_even_if_other_free'])
                check(case['other_required_cut']==(float(low) if low<=1 else None))
    data=json.loads((folder/'pages.json').read_bytes())
    check(data['qualification'] is False and data['component_only'] and data['pages']==[4096,1024,2048])
    check([p['policy'] for p in data['rows']]==['reference','single_json_bind'])
    out={}
    for row in data['rows']:
        name=row['policy']
        check(len(row['batches'])==3)
        for batch in row['batches']:
            for size in data['pages']:
                v=batch[str(size)]
                check(all(type(x)==int and x>0 for x in v.values()))
                check(v['total_ns']==sum(x for k,x in v.items() if k.endswith('_ns') and k!='total_ns'))
        check(row['mean']=={str(size):{k:mean(b[str(size)][k] for b in row['batches']) for k in row['mean'][str(size)]}
                                  for size in data['pages']})
        out[name]={str(size):[b[str(size)]['total_ns']-b['4096']['total_ns'] for b in row['batches']]
                   for size in (1024,2048)}
    return dict(qualification=False,independent_files=2*3*3*64,readbacks=2*3*3*64,
                source_writes=2*3*3*48,delta_ns=out,uniform_cut_T=record['arms']['T']['minimum_uniform_cut'])
if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
