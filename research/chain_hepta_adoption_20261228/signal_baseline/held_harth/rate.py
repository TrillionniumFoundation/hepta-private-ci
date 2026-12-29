"""Pair actual route success counts with per-fold measured time, excluding fitting."""
from pathlib import Path
from fractions import Fraction as F
import statistics,json,math
def check(test,label):
    if not test:raise ValueError(label)
def compute(d):
    out={}
    for task,r in d.items():
        a,b=r['hits']
        t={k:sum(statistics.median(list(map(F,times))) for times in rows)for k,rows in r['times'].items()}
        check(r['row_count']==sum(r['draws']) and 0<a<b<=r['row_count'],'counts')
        check(set(t)==set('SDM') and all(v>0 for v in t.values()),'timings')
        for k in 'SDM':
            check(len(r['times'][k])==r['folds']and all(len(x)==6 and min(x)>0 for x in r['times'][k]),'six orders')
        base=F(a,t['S'])
        out[task]={k:dict(seconds=float(v/10**9),correct_per_second=float(10**9*n/v),
            rate_change_pct=float(100*(n/v/base-1)),overhead_pct=float(100*(v/t['S']-1)),
            time_saving_needed_pct=float(100*(1-n/v/base)))for k,v in t.items() for n in [a if k=='S' else b]}
        for k in 'DM':
            check(t[k]*5<=6*t['S'] and b*t['S']<a*t[k],'observed trade-off')
    return dict(rows=sum(r['row_count']for r in d.values()),hits=[sum(r['hits'][i]for r in d.values())for i in (0,1)],
        group_constraints=sum(r['groups']for r in d.values()),lower=sum(r['lower']for r in d.values()),metrics=out)
if __name__=='__main__':
    print(json.dumps(compute(json.loads(Path('observed.json').read_bytes())),sort_keys=True,indent=1))
