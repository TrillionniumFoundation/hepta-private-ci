"""Read sealed rows only. No candidate/reference import or update."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from decimal import Decimal, localcontext
import json, hashlib
R=Path('/tmp/a053-markov-box-first-v1/child/TRANSITIONS.original.jsonl')
O=Path('/tmp/a053-markov-box-postrun-v1')
raw=R.read_bytes()
assert len(raw)==93569 and hashlib.sha256(raw).hexdigest()=='bab5ff73bc51b6f15906091b39a0358c45c13f44d6f52f82c2c4cde9d7f45209'
rows=[json.loads(x) for x in raw.splitlines()]
assert len(rows)==116
M=1073741824
def exact(x):return [x.numerator,x.denominator]
def dec(x):
    with localcontext() as c:
        c.prec=24
        return str(Decimal(x.numerator)/Decimal(x.denominator))
def count(rs):
    c=Counter(r['decision'] for r in rs)
    return {'plus':c[1],'minus_including_tie':c[-1],'fallback':c[0]}
widths=[r['bounds'][1]-r['bounds'][0] for r in rows]
mean=Fraction(sum(widths),116*M)
s={'schema':'a053.markov-box.saved-value-summary.v1','original_jsonl':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'candidate_imports':0,'reference_imports':0,'scientific_replays':0,'decisions':count(rows),'width_mean_exact':exact(mean),'width_mean_decimal':dec(mean),'width_min_units':min(widths),'width_max_units':max(widths),'zero_width_rows':widths.count(0),'full_width_rows':widths.count(M),'tracks':[],'parameter_coverage_calibrated':False,'averaging_scope':'unweighted fixed finite diagnostics, not a data distribution estimate'}
for name in dict.fromkeys(r['track'] for r in rows):
    rs=[r for r in rows if r['track']==name];last=rs[-1]
    w=Fraction(last['bounds'][1]-last['bounds'][0],M)
    s['tracks'].append({'id':name,'steps':len(rs),'decisions':count(rs),'last_bounds_q30':last['bounds'],'last_width_exact':exact(w),'last_width_decimal':dec(w),'last_decision':last['decision'],'last_true_posteriors':[{'exact':t['posterior'],'decimal':dec(Fraction(*t['posterior']))} for t in last['truths']]})
risks=[Fraction(*t[k]) for r in rows for t in r['truths'] for k in ('risk_delta_minus','risk_delta_plus')]
assert len(risks)==456 and all(x<=0 for x in risks)
s['risk_records']={'strictly_negative':sum(x<0 for x in risks),'equal_zero':sum(x==0 for x in risks),'positive':sum(x>0 for x in risks)}
b=(json.dumps(s,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (O/'READ_ONLY_SUMMARY_V1.json').open('xb') as f:f.write(b)
print(json.dumps({'summary_bytes':len(b),'summary_sha256':hashlib.sha256(b).hexdigest(),'summary':s},ensure_ascii=False))
