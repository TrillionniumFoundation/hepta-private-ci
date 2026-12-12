"""Offline recomposition from aggregate records and anonymous per-profile panel."""
from pathlib import Path
from itertools import combinations

from hashlib import sha256
import json
root=Path(__file__).resolve().parent
def h(name):return sha256((root/name).read_bytes()).hexdigest()
def read(name):return json.loads((root/(name+'.json')).read_bytes())
def same(a,b):assert abs(a-b)<2.e-11,(a,b)
def mean(z):return sum(z)/len(z)
def check():
    for row in (root/'CHECKSUMS.sha256').read_text().splitlines():
        val,name=row.split('  ');assert val==h(name)
    T='gscfo'
    z=read('powerset');v=read('profile_scores');a=read('align')
    assert a['plan']==z['plan_sha']==h('align_plan.json')
    old=read('test')
    assert old['plan_sha']==h('plan.json')
    assert len(v)==31 and len(set(z['aggregate'])-set(v))==0
    same(a['summary']['strip0_bundle0']['gs'],old['summary']['after_open']['means']['gs'])
    same(a['summary']['strip1_bundle1']['gs'],z['aggregate']['gs']['new'])
    assert sum(g['metrics']['gs']['actions']for row in a['results'].values()for k,g in row.items()if k=='strip1_bundle1')==4718
    for name,rows in v.items():
        assert len(rows)==17 and all(len(row)==5 and all(0<=item<=1 for item in row)for row in rows)
        for dm,b in [('airline',rows[:7]),('retail',rows[7:]),('aggregate',rows)]:
            r=z['aggregate'][name]if dm=='aggregate'else z[dm]['scores'][name]
            if dm!='aggregate':
                choices=read('selection_'+dm)
                assert choices==z[dm]['dev']
                entry=choices[name];vals=entry['scores']
                assert entry['lam']==[.03,.3,3.,30.,300.][vals.index(max(vals))]
            for t,col in zip(T,zip(*b)):same(mean(col),r['sources'][t])
            same(mean([mean(row)for row in b]),r['all'])
            same(mean([mean(row[:2])for row in b]),r['old'])
            same(mean([mean(row[2:])for row in b]),r['new'])
    for j,t in enumerate(T):
        acc=[]
        for k in range(1,5):
            tier=[]
            for ss in combinations(T.replace(t,''),k):
                x=''.join(ss);y=''.join(w for w in T if w in x+t)
                delta=[mean([a[i]-b[i]for a,b in zip(v[y],v[x])])for i in range(5)]
                tier.append(mean(delta[:j]+delta[j+1:]))
            acc.append(mean(tier))
        same(mean(acc),z['increment'][t]['other'])
    # Select the whole subset on development groups, separately by domain.
    pick={dm:max(z[dm]['dev'],key=lambda x:max(z[dm]['dev'][x]['scores']))for dm in ['airline','retail']}
    dev_choice=v[pick['airline']][:7]+v[pick['retail']][7:]
    print('dev selection',pick,mean([mean(row)for row in dev_choice]))
    edges=[(g,s)for g in v for s in v if len(g)+1==len(s)and set(g)<set(s)]
    print('decreases',sum(z['aggregate'][g]['all']>z['aggregate'][s]['all'] for g,s in edges),'of',len(edges))
    assert len(edges)==75
    print('verified 31 subsets, 17 profiles, 5 sources')
if __name__=='__main__':check()
