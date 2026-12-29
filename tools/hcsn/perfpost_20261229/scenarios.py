"""Exact pre/post budget cut requirements with unchanged other costs."""
from fractions import Fraction as Q
import json,sys
from pathlib import Path
DEN=1_025_000
def frontier(table):
    assert len(table)==4
    out={}
    for which in (0,1):
        pieces=[]
        for slot,a,b in table:
            if which:a,b=b,a
            pieces.append((slot,a,b))
        def bound(x):
            y,i=min(((DEN-a*x)/b,i) for i,a,b in pieces)
            return min(Q(1),y),i
        candidates={Q(0),Q(1)}
        for i,a,b in pieces:
            candidates.add(Q(DEN,a))
            candidates.add(Q(DEN-b,a))
            for _,c,d in pieces:
                if b*c!=a*d:candidates.add(Q(DEN*(b-d),b*c-a*d))
        points=[]
        for x in sorted(candidates):
            if 0<=x<=1:
                y,i=bound(x)
                if y>=0 and (x==0 or x==1 or any(DEN-a*x==b*y for _,a,b in pieces)):
                    points.append((x,y))
        corners=[]
        for x,y in points:
            while len(corners)>=2:
                p,q=corners[-2];r,s=corners[-1]
                if (r-p)*(y-s)!=(s-q)*(x-r):break
                corners.pop()
            corners.append((x,y))
        cases=[]
        for x in [Q(0),Q(1,4),Q(1,3),Q(2,5),Q(1,2),Q(2,3),Q(3,4),Q(1)]:
            y,i=bound(x)
            cases.append(dict(kept_fraction=str(x),tightest_slot=i,
                    other_required_cut=float(1-y) if y>=0 else None,
                    impossible_even_if_other_free=y<0))
        out['after' if which else 'before']=dict(corners=[[str(x),str(y)] for x,y in corners],cases=cases)
    high=max(a+b for _,a,b in table)
    return dict(records=table,uniform_speedup_needed=high/DEN,minimum_uniform_cut=1-DEN/high,
                overage_if_both_halved_us=[(a+b)/2-DEN for _,a,b in table],profiles=out)
def prior(root):
    sys.path.insert(0,str(root/'tools/hcsn/perfcharge_20261229'))
    import capture,analyze
    data=capture.unpack((root/'research/hcsn_perf_actual_20261229/CAPTURE.txt').read_text())
    original=analyze.audit(data)
    assert len(original['trials'])==10
    rows=original['trials'][2:]
    return dict(qualification=False,mode='local',source=original['input_digest'],budget_us=DEN,
                arms={a:frontier([[r['slot'],r['counters']['actor_pre_B_us'],r['counters']['actor_post_B_us']]
                                  for r in rows if r['arm']==a]) for a in 'RT'})
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(prior(Path(sys.argv[1])),indent=2,sort_keys=True))
