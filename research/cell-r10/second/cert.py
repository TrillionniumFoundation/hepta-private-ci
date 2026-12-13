"""Check a classwise sufficient bound and replay heterogeneous results independently."""
from pathlib import Path
import csv,json,hashlib,sys
from fractions import Fraction
from math import comb
from rank_bound import tail,choose
from collections import Counter
ROOT=Path(__file__).resolve().parent
def calendar(n,budget=Fraction(1,3000)):
    r=n//10+1
    m=1
    while Fraction(comb(n,r),comb(n+m,r))>budget:
        m+=1
    assert tail(m,1,n,r)<=budget<tail(m-1,1,n,r)
    return {'calibration_count_sufficient':m,'upper_if_calibration_10':float(tail(10,1,n,r))}
def verify():
    for line in (ROOT/'mixed.sha256').read_text().splitlines():
        h,p=line.split()
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h
    records=list(csv.DictReader((ROOT/'mixed.csv').read_text().splitlines()))
    groups=[row for row in records if row['class']!='oos']
    assert len(groups)==len({r['class']for r in groups})==150
    assert all(int(r['count'])==30 for r in groups)
    foreign=next(row for row in records if row['class']=='oos')
    assert int(foreign['count'])==1000
    report=json.loads((ROOT/'mixed.json').read_text())
    assert report['rank']==choose(1500,{30:150})
    ids=list(csv.DictReader((ROOT/'mixed_positions.csv').read_text().splitlines()))
    assert len(ids)==549
    for k in ['cover','risk']:
        selected=[int(t[k])for t in ids]
        assert min(selected)>=0 and max(selected)<5500 and len(set(selected))==549
    for k,s in report['policies'].items():
        fee=0 if k.startswith('cold')else 549
        assert s['paid_history']==fee and 0<=s['purchased_negative']<=fee and s['current_queries']==0
        assert s['known_false']==sum(int(r[k])for r in groups)
        assert s['worst']==max(int(r[k])for r in groups)
        assert s['violations']=={r['class']:int(r[k])for r in groups if int(r[k])>3}
        assert s['missed']==1000-int(foreign[k])
        assert s['empirical_pass']==(s['missed']<=248 and not s['violations'])
        if k.endswith('mondrian'):
            global_key=k.replace('mondrian','global')
            assert all(int(r[k])<=int(r[global_key])for r in records)
        print(k,s['missed'],s['worst'],len(s['violations']),s['empirical_pass'])
    print({n:calendar(n)for n in [10,20,30]})
if __name__=='__main__':
    verify()
