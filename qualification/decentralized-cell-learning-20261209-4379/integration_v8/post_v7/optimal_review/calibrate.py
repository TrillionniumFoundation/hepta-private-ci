"""Re-evaluate all-or-none positive surplus after parallel overhead is shared."""
from math import comb
from fractions import Fraction as F
import json
from pathlib import Path
d=Path(__file__).parent
rows=[]
for s in range(1,9):
    plans=json.loads((d/('EXACT.json' if s==7 else 'EXACT8.json')).read_text())[-1] if s>=7 else None
    if plans:
        batches={len(p) for q,p in plans['policy']}
        assert batches=={s+1}
        assert 2*(max(batches)-s)<F(plans['exact'])
    vals={}
    for b in sorted({s,s+1,6*s}):
        free=7*(32-s)-2*s-F(2*b,6)
        bad=[(k,F(comb(32-k,s),comb(32,s))) for k in range(33) if free-16*k<=0]
        first,p=bad[0]
        assert p==max(v for k,v in bad)
        vals[b]=dict(g0=str(free),first_bad=first,max_false_pass=str(p),risk=float(p),ok=p<=F(1,20))
        assert (s==8)==vals[b]['ok']
    rows.append(dict(s=s,designs=vals))
(d/'CALIBRATION.json').write_text(json.dumps(rows,indent=1)+'\n')
for r in rows[-2:]:print(r)
