"""Independent numerical replay. Python stdlib only, no source text or git."""
import csv
import json
from pathlib import Path
import struct
from collections import Counter

def batches(root):
    classes=list(csv.DictReader((root/'classes.csv').read_text().splitlines()))
    names=sorted(t['label']for t in classes if t['label']!='oos')
    assert len(classes)==151 and len(set(names))==150
    names.append('oos')
    rank=list(struct.iter_unpack('>HBB',(root/'incumbent.bin').read_bytes()))
    obs=list(struct.iter_unpack('BBB',(root/'observations.bin').read_bytes()))
    assert len(rank)==len(obs)==5498
    assert sorted(r for r,p,w in rank)==list(range(5498))
    auto=set()
    for group in range(150):
        candidates=sorted((r,i)for i,(r,p,w)in enumerate(rank)if p==group and r<1220)
        limit=2 if names[group] in ('user_name','where_are_you_from')else 3
        auto.update(i for _,i in candidates[:limit])
    paid=sorted(set(range(5498))-auto,key=lambda i:rank[i][0])[:549]
    paid.sort()
    assert len(auto)==394 and len(paid)==549
    assert all(z<150 and w<150 for _,z,w in rank)
    assert all(t<=150 and b<16 and (r<150 or r==255)for t,b,r in obs)
    accepted={int(j):names.index(k) for j,k in (s.split()for s in (root/'answers.txt').read_text().splitlines())}
    assert len(accepted)==113 and set(accepted)<=set(range(1,550))
    for j,i in enumerate(paid,1):
        _,mask,reason=obs[i]
        assert (reason==accepted.get(j,255)) and bool(mask&8)==(reason<150)
        assert not (mask&1 and not mask&2 or mask&2 and not mask&4)
    assert all(obs[i][1:]==(0,255)for i in set(range(5498))-set(paid))
    return classes,names,rank,obs,auto,paid

def replay(root,verbose=True):
    cs,names,rank,obs,auto,paid=batches(root)
    actual=Counter(t for t,_,_ in obs)
    assert actual[150]==1000 and sum(actual.values())==5498
    groups=Counter(obs[i][0]for i in paid)
    rows=json.loads((root/'results.json').read_text())
    for col in rows['policies']:
        p=col['policy']
        keep={'auto':lambda t,b:True,'oracle':lambda t,b:t<150,'reject_all_paid':lambda t,b:False}
        masks={'llm':8,'r9_z':1,'r9_both':2,'all150':4}
        reject=auto|{i for i in paid if not keep.get(p,lambda t,b:b&masks[p])(*obs[i][:2])}
        errors=Counter(obs[i][0]for i in reject)
        for row in cs:
            v=names.index(row['label'])
            assert int(row[p])==errors[v] and int(row['count'])==actual[v]
            assert actual[v]==(1000 if v==150 else 29 if names[v]in ('user_name','where_are_you_from')else 30)
            assert int(row['paid'])==groups[v]
        rate=max(errors[i]/actual[i]for i in range(150))
        exceeded={names[i]:errors[i]for i in range(150)if errors[i]*10>actual[i]}
        loss=lambda j:sum(rank[i][j]==obs[i][0]for i in reject)
        miss=actual[150]-errors[150]
        assert col['missed']==miss and col['known_false']==len(reject)-errors[150]
        assert col['unknown_blocked']==errors[150] and col['worst']==rate
        assert col['violating_counts']==exceeded and col['violations']==len(exceeded)
        assert col['goal']==(miss<=248 and not exceeded) and col['z_loss']==loss(1) and col['w_loss']==loss(2)
        assert col['queries']==(0 if p in ('auto','reject_all_paid')else 549)
        if verbose:
            print(p,miss,len(exceeded),col['goal'])
    diag=rows['diagnostics']
    assert diag['paid_unknown']==groups[150] and diag['paid_known']==549-groups[150]
    assert diag['exact_explanations']==sum(t==r for t,b,r in obs)
    assert diag['explanations']==sum(r!=255 for t,b,r in obs)
    return rows

if __name__=='__main__':
    replay(Path(__file__).resolve().parent)
