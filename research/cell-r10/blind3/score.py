"""Reproduce the three disjoint-context decisions and paired contrasts from integers."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import csv,random,json
p=Path(__file__).resolve().parent
rows={int(r[0]):list(map(int,r[1:]))for r in csv.reader((p/'key.csv').open())}
assert sorted(rows)==list(range(1,97))
def parse(k):
    b=(p/(k+'.ids')).read_bytes()
    assert sha256(b).hexdigest()==(p/(k+'.locked')).read_text().strip()
    take=list(map(int,b.split()))
    ans=[r.split()for r in (p/(k+'.answers')).read_text().splitlines()if r.strip()]
    pairs={int(i):'ABCD'.index(v)for i,v in ans}
    assert set(pairs)==set(take)and len(ans)==len(take)==len(pairs)
    assert Counter((i-1)//12 for i in pairs)=={j:(12 if k=='audit'else 4)for j in range(8)}
    return pairs
def summary(plan):
    return {i:r[3+plan.get(i,r[2])]for i,r in rows.items()}
def contrast(a,b):
    rng=random.Random(74513)
    diff=Counter();up=down=0
    for i in a:
        diff[rows[i][0]]+=a[i]-b[i]
        up+=a[i]>b[i];down+=a[i]<b[i]
    size=Counter(v[0] for v in rows.values())
    vals=[]
    for _ in range(10000):
        ix=rng.choices(list(diff),k=len(diff))
        vals.append(sum(diff[g] for g in ix)/sum(size[g]for g in ix))
    vals.sort()
    return [up,down,up-down,round(vals[249]*100,3),round(vals[9750]*100,3)]
a,h,c=map(parse,['auto','hia','audit'])
ref=set();gap=set()
scores={i:68*(100-a)*b-600*a for i,a,b in [list(map(int,line.split()))for line in (p/'preview.scores').read_text().splitlines()]}
for k in range(8):
    seq=list(range(12*k+1,12*k+13))
    assert set(h).intersection(seq)==set(sorted(seq,key=lambda i:-scores[i])[:4])
    gap.update(sorted(seq,key=lambda i:rows[i][1])[:4])
    ref.update(sorted(seq,key=lambda i:sha256(('blind10/hash/'+str(i)).encode()).hexdigest())[:4])
plans={'always_first':{},'agent':a,'hia':h,'agent_paired':{i:c[i]for i in a},'hia_paired':{i:c[i]for i in h},'gap_paired':{i:c[i]for i in gap},'hash_paired':{i:c[i]for i in ref},'all_paid':c}
q={k:summary(v)for k,v in plans.items()}
out=dict(totals={k:[len(plans[k]),sum(v.values()),round(sum(v.values())-len(plans[k])*.02,2)]for k,v in q.items()},
         topics=len(set(v[0]for v in rows.values())),overlap=len(a.keys()&h.keys()),recall4=sum(any(r[3:])for r in rows.values()),
         contrasts={l+'-'+r:contrast(q[l],q[r])for l,r in [('hia','agent'),('hia_paired','agent_paired'),('hia_paired','hash_paired'),('hia_paired','gap_paired'),('agent','always_first'),('hia','always_first')]})
print(json.dumps(out,indent=2,sort_keys=True))
