"""Future-label perturbations and an independent audit of relative wins and losses."""
from evolve import HERE, predict, np, csv, gzip, json
from collections import Counter, defaultdict
import hashlib
digests=['493a49c769bcb15e260cc8908ca5d372efc7d4425cdec27894f19deabb30053b',
         'a9caf3e345030c3b0710dec5303a7283a8569abdc98d4bd9003f148ccf67c2af']
def check_panel(f,digest):
    data=(HERE/(f+'.json.gz')).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    panel=json.loads(gzip.decompress(data))
    chron=0
    group=defaultdict(list)
    for name,h,constant,window in panel:
        group[h].append(name)
        assert not constant and len(window)==6
        for n,s,train,gap in window:
            v=bytearray.fromhex(s)
            assert n>0 and len(v)>n
            # Current and future labels are inverted. Neither the current vote
            # nor any prior vote is allowed to change. This isolates the selector.
            i=n+int(hashlib.sha256(s.encode()).hexdigest(),16)%(len(v)-n)
            for k in range(i,len(v)):v[k]^=128
            x,maj,y=predict((n,s,train,gap))
            z,b,label=predict((n,v.hex(),train,gap))
            assert np.array_equal(z[:,:i-n+1],x[:,:i-n+1]) and np.array_equal(maj,b)
            assert np.array_equal(1-y[i-n:],label[i-n:])
            chron+=1
    rows=list(csv.DictReader((HERE/(f+'.csv')).open()))
    follow=list(csv.DictReader((HERE/'followup.csv').open()))
    follow=[r for r in follow if r['series'].startswith(f[0])]
    for a,b in zip(rows,follow,strict=True):
        assert (a['id'],a['window'],a['gate'],a['n'])==(b['series'],b['window'],b['gate'],b['n'])
        assert int(a['diff_inherited'])==0
        if int(a['window'])<3:assert int(a['diff_same_parent'])==int(a['author'])==0
    print(f,chron,'causal checks', [u for u in group.values() if len(u)>1])
    assert len(rows)==chron
    counts=Counter()
    scores={}
    for a in rows:
        delta=int(a['inherited'])-int(a['same_parent'])
        m=int(a['diff_same_parent'])
        assert abs(delta)<=m<=int(a['n']) and (delta+m)%2==0
        counts.update(wins=(m+delta)//2,losses=(m-delta)//2,changes=m,points=int(a['n']),other=int(a['author']!='0'))
        scores.setdefault(a['id'],[]).append(delta/int(a['n']))
    print(counts)
    averages=[np.mean([np.mean(scores[name])for name in members])for members in group.values()]
    print('equal-sign-group sensitivity',np.mean(averages))
    return set(group)
if __name__=='__main__':
    a,b=[check_panel(f,h) for f,h in zip(('Weekly','Daily'),digests)]
    print('shared sign strings',len(a&b))
    values=list(csv.DictReader((HERE/'tests.csv').open()))
    assert len(values)==80 and sum(float(r['holm'])<.05 for r in values)==5
