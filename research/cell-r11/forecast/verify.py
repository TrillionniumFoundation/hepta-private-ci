import csv,hashlib,itertools
from pathlib import Path
from collections import Counter
from reserve import HERE,summarize,CAPS,Fixed,q
for line in (HERE/'freeze.sha256').read_text().splitlines():
    h,path=line.split()
    assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==h
rows=list(csv.reader((HERE/'panels.csv').open()))[1:]
assert len(rows)==420*24
keys=Counter()
observed=[]
for tag,i,h,d,rule,cap,*rest in rows:
    nums=list(map(int,rest))
    n,issued,m,c,peak,bound,extra=nums
    upper=cap=='uncapped'
    if not upper:
        assert max(0,c-1000*n)<=peak<=bound<=int(cap)
        if int(cap)<=9000:assert issued==0
    assert c<=1050*n and 10*m<=min(n,issued+30)
    assert c-1000*(n-issued)-10000*m in range(999*issued+1)
    keys[(tag,i,h,d,rule,cap)]+=1
    observed.append([tag,i,h,d,rule,cap if upper else int(cap),*nums])
assert set(keys.values())=={1}
assert [[str(x)for x in r]for r in summarize(observed)]==list(csv.reader((HERE/'summary.csv').open()))[1:]
# 200 successful paid reviews make the old limits slack at the first offer.
# Exercise both sides of the exact inequality, rejection, cancellation and worst payment.
for w,offset in itertools.product(range(1000),[-1,0]):
    v=Fixed(9000+w+offset);v.n=v.review=200;v.cost=200000
    v.audit()
    order=v.reserve(w,1000)
    assert (order[0] is not None)==(offset==0)
    if offset==0:
        assert v.difference()==9000+w
        v.resolve(order,1000,None)
        assert v.difference()==0
        order=v.reserve(w,1000)
        v.resolve(order,1000,w+1)
        assert v.difference()==9000+w
print('10080 panel rows, 24 totals, 2000 exact threshold cases OK')
