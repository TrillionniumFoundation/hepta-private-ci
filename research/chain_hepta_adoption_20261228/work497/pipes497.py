"""Exercise the exact P497 store and fetch path on mixed synthetic data."""
from pathlib import Path
from contextlib import ExitStack
import tempfile,runpy,random
P=Path(__file__).resolve().parent
r=runpy.run_path(str(P/'run497.py'))
h=runpy.run_path(str(r['base']))
g=h['operate'].__globals__
s={};old,new=r['install'](h,s)
need=r['require']
rng=random.Random(170)
a=rng.randbytes(100352)
b=b''.join((x if i%3==0 else bytes(len(x))if i%3==1 else rng.randbytes(len(x)))for i,x in enumerate(r['split'](a)))
ref={1:a,2:b};payload=dict(ref);entries={}
with tempfile.TemporaryDirectory()as t,ExitStack()as exits:
    peers=[h['Provider'](Path(t),i)for i in range(3)]
    for p in peers:exits.callback(p.close)
    for i,v in enumerate((1,2,1)):
        if i<2:
            entries[v]=g['publish'](payload,v,entries[1]['pin']if i else None,[],'12'*32,'34'*32,peers)
        if i==1:peers[0].close()
        data,route=g['fetch'](entries[v],peers)
        need(data==ref[v]and len(route)==25 and (not i or 0 not in route))
    need(not old and not new and not payload)
need(all(p.done and p.stats['status']==0 for p in peers))
length=sum(min(x) for x in s['lengths'])
need(sum(p.stats['stored_B']for p in peers)==2*(100352+length))
need(sum(p.stats['fetched_B']for p in peers)==2*100352+length)
need(sum(p.stats['sent_to_store_B']+p.stats['reply_B']for p in peers)==4*100352+3*length+10700)
print('PASS synthetic exact transfer, headers and recovered bytes')
