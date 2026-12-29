"""Cross-check selected adjacent rates and all cases with an encoded input."""
import json,runpy,hashlib
from decimal import Decimal as D,localcontext
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent
ref=P/'reference.py'
if hashlib.sha256(ref.read_bytes()).hexdigest()!='87c70da9e413335ff78c3bd928bfca5eb5a9508173ecc520e5c7222eaed93219':
    raise ValueError('reference')
data=runpy.run_path(str(ref))
m=runpy.run_path(str(P/'interval.py'))
U,S=m['U'],m['S']

def solve():
    counts=Counter()
    diff=Counter()
    intervals=Counter()
    example=[]
    for kind,x,d,a,origin in data['stream']():
        if not origin: continue
        r,t=origin
        h,y=data['exact'](x,d,a)
        result,stage=m['one'](x,d,r,t,data['keep'])
        counts[kind]+=1
        intervals[stage]+=1
        if result is None:
            diff['undecided']+=1
            continue
        # Independent decimal spot-check, not the basis for certification.
        if r*t>64*S:
            q=D(d*U)
        elif r*t==0 or d*U==x:
            q=D(x)
        else:q=D(d*U)+D(x-d*U)*(-D(r*t)/S).exp()
        if result!=(round(q),round(q/U)):
            raise ValueError((x,d,r,t,result,q))
        diff['verified']+=1
        diff['hidden_changed']+=h!=result[0]
        diff['direct_changed']+=y!=result[1]
        diff['double_changed']+=m['nearest'](h,U)!=result[1]
        if kind=='adjacent':
            example.append([r,a,y,result[1],stage])
    if [row[3] for row in example]!=[0,1]:raise ValueError('adjacent')
    if sum(counts.values())!=770:raise ValueError('count')
    return dict(rows=dict(counts),status=dict(intervals),comparison=dict(diff),adjacent=example)
with localcontext()as ctx:
    ctx.prec=165
    print(json.dumps(solve(),sort_keys=True,indent=1))
