"""Exploratory upper certificates for picking at most one precomputed expert per stream."""
from pathlib import Path
from fractions import Fraction
import itertools,json,math,sys
D=Path(__file__).resolve().parent
TAGS=['c','xml','standard','prose','switch']
def load(name):
    return json.loads((D/(name+'.json')).read_bytes())
def cert(rows,budget,target,column):
    # Any multiplier b >= 0 gives objective <= b*budget + sum_s max_a(score[s,a]-b*loss[s,a]).
    candidates={Fraction(0)}
    for row in rows:
        for a,b in itertools.combinations(row,2):
            if a[0]==b[0]:continue
            rate=Fraction(a[column]-b[column],a[0]-b[0])
            if rate>0:candidates.add(rate)
    def objective(lam):
        p,q=lam.as_integer_ratio()
        residuals=[max(q*x[column]-p*x[0]for x in row)for row in rows]
        return Fraction(p*budget+sum(residuals),q)
    bound,rate=min((objective(r),r) for r in candidates)
    p,q=rate.as_integer_ratio()
    envelopes=[]
    for row in rows:
        m=max(q*z[column]-p*z[0] for z in row)
        ties=[z[0]for z in row if q*z[column]-p*z[0]==m]
        envelopes.append(dict(maximum=m,min_loss=min(ties),max_loss=max(ties)))
    assert sum(r['min_loss']for r in envelopes)<=budget
    assert p==0 or sum(r['max_loss']for r in envelopes)>=budget
    return dict(rate=[p,q],envelope=envelopes,upper=list(bound.as_integer_ratio()),floor=math.floor(bound),
                target=target,excluded=bound<target)
def main():
    total=load('aggregate')
    names=total['arms']
    rows=[]
    for tag in TAGS:
        groups=load(tag)['groups']
        row=[]
        for name in names:
            s=groups['stream']['arms'][name]
            row.append((s['lost'],s['hits'],groups['recent']['arms'][name]['complete'],s['nll'],s['brier']))
        rows.append(row)
    final=total['groups']
    stream=final['stream']['arms']
    strong=stream['gated_attention']
    budget=stream['copy']['lost']
    h=strong['hits']+1
    m=final['recent']['arms']['dictionary']['complete']+1
    bc=cert(rows,budget,h,1)
    sc=cert(rows,budget,m,2)
    count=0;eligible=0;both=0;best_hits=None;best_spans=None;cheapest=None
    for path in itertools.product(range(len(names)),repeat=len(TAGS)):
        count+=1
        outcome=[s[j]for s,j in zip(rows,path,strict=True)]
        loss=sum(z[0]for z in outcome)
        hits=sum(z[1]for z in outcome)
        spans=sum(z[2]for z in outcome)
        if loss<=budget:
            eligible+=1
            if best_hits is None or hits>best_hits[0]:best_hits=(hits,path)
            if best_spans is None or spans>best_spans[0]:best_spans=(spans,path)
        if hits<h or spans<m:continue
        if sum(z[3]for z in outcome)>=strong['nll'] or sum(z[4]for z in outcome)>=strong['brier']:continue
        if cheapest is None or loss<cheapest[0]:cheapest=(loss,path)
        both+=loss<=budget
    assert count==len(names)**len(TAGS)
    assert best_hits[0]<=bc['floor']and best_spans[0]<=sc['floor']
    print(json.dumps(dict(order=TAGS,heads=names,constrained_hits=best_hits,constrained_spans=best_spans,
              least_loss_for_other_gates=cheapest,threshold=budget,count=count,within_budget=eligible,
              satisfying=both,hits_dual=bc,spans_dual=sc),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
