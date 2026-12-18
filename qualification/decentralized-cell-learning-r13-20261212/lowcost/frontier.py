"""Empirical lower envelope for disjoint precision menus and an exogenous migration probability."""
from pathlib import Path
import itertools,json
from fractions import Fraction
HERE=Path(__file__).resolve().parent
def curves(minimum,bits):
    t=json.loads((HERE/'totals.json').read_bytes())['arms']
    z=json.loads((HERE/'temporal.json').read_bytes())['totals']
    a=json.loads((HERE/'fairbp.json').read_bytes())['totals']
    result={}
    for m,v in t.items():
        q=v[bits]
        if q['accuracy']<minimum:continue
        full=q['online']
        result[m+'-full']=(full,q['online_plus_all_migrations']-full)
        if m in z and bits!='64':
            u=z[m][bits]
            result[m+'-delta']=(u['online'],u['plus_all_migrations']-u['online'])
    if a[bits]['ok']/171677>=minimum:
        q=a[bits]
        result['sortedBP-full']=(q['online'],q['full_with_all']-q['online'])
        if bits!='64':
            result['sortedBP-delta']=(q['temporal'],q['temporal_with_all']-q['temporal'])
    return result
def solve_frontier(c):
    if not c:return []
    points={Fraction(0),Fraction(1)}
    for (u,v),(a,b) in itertools.combinations(c.values(),2):
        if v==b:continue
        p=Fraction(u-a,b-v)
        if 0<p<1:points.add(p)
    stages=[]
    p=sorted(points)
    for a,b in zip(p,p[1:]):
        t=(a+b)/2
        k=min(c,key=lambda key:c[key][0]+t*c[key][1])
        if stages and stages[-1]['mode']==k:
            stages[-1]['to']=float(b)
        else:
            stages.append(dict(mode=k,start=float(a),to=float(b),online=c[k][0],slope=c[k][1]))
    return stages
def frontier():
    return {str(g):{bits:solve_frontier(curves(g,bits))for bits in ['64','16','8']} for g in [.68,.685,.686]}
if __name__=='__main__':
    result=frontier()
    (HERE/'frontier.json').write_text(json.dumps(result,indent=1)+'\n')
    print(result)
