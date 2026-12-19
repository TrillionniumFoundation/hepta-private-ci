"""Compact checks for the published bounds. Full replay is evaluate.py."""
from fractions import Fraction as F
from pathlib import Path
from math import comb
import json
from exact import probability, first_passage
from evaluate import N,D,bracket,precise,certify

data = json.loads(Path(__file__).with_name('bounds.json').read_bytes())
certify()
assert 2*186**2>261**2
assert data['grid_ratio'] == [1025,1024]
assert data['bet_comparisons']>=16000
assert {r['steps'] for r in data['bounds']}==set(N)
assert len(data['bounds'])==len(D)*len(N)
assert set(data['raw_sha256'])=={'envelope','relaxed','strict'}
short = data['short_exact']
assert len(short['counts']) == 23
assert short == first_passage()
survived = [1]
by_time = {(n,k):cnt for n,k,cnt in short['counts']}
for n in range(1,41):
    row = []
    for k in range(n+1):
        mass = sum(survived[j] for j in (k-1,k) if 0<=j<n)
        row.append(mass-by_time.get((n,k),0))
        assert 0<=row[-1]<=comb(n,k)
    survived = row
assert (1-F(sum(survived),1<<40)) == probability(short,40,F(1,2))
for d in D:
    p = F(100+d,200)
    rows = [row for row in data['bounds'] if row['mean_percent']==d]
    assert [row['steps'] for row in rows] == list(N)
    prev = F(0)
    for row in rows:
        n = row['steps']
        base,_ = map(F,row['fixed'])
        lo,hi = map(F,row['hit'])
        a,b = map(F,row['combined'])
        c,e = map(F,row['paths'])
        m,M = map(F,row['miss_36'])
        assert 0<=base<=c<=a<=lo<=hi<=b<=e<=1 and hi>=prev
        assert max(lo,1-M)<=min(hi,1-m)
        if n<=40:
            prob = probability(short,n,p)
            assert bracket(prob,prob)==row['hit'] and precise(prob)==row['exact_ratio_hex']
        if d==0:
            assert hi<=F(1,40)
        prev = lo
print('Verified exact short paths and 30 nested probability intervals')
