"""Independent recomposition and exact-cover DP; Python standard library only."""
from pathlib import Path
import json,hashlib,math
from statistics import mean
from functools import lru_cache
P=Path(__file__).resolve().parent
def h(name):return hashlib.sha256((P/name).read_bytes()).hexdigest()
def read(name):return json.loads((P/(name+'.json')).read_bytes())
def equal(a,b):assert abs(a-b)<2e-10,(a,b)
T='gscfo'
def verify():
    for x in (P/'CHECKSUMS.sha256').read_text().splitlines():
        v,name=x.split('  ');assert h(name)==v
    budget=read('budget');graph=read('graph')
    assert h('budget_plan.json')==budget['plan']and h('graph_plan.json')==graph['plan']
    d=read('budget_train')
    for mode,panels in read('budget_panels').items():
        for s,rows in panels.items():
            assert len(rows)==10 and all(len(row)==17 for row in rows)
            u=budget[mode][s]
            equal(mean(map(mean,rows)),u['all'])
            equal(mean(map(mean,rows))-mean(map(mean,panels['gs'])),u['pair']['delta'])
            sources={t:0 for t in s};nr=nt=0
            for i in range(10):
                selected=[r for L in d.values()for r in L if r['round']==i and r['s']==s]
                assert len(selected)==2 and sum(sum(r['ep'].values())for r in selected)==204
                for r in selected:
                    nr+=r['nrows'];nt+=r['tools']
                    assert [.03,.3,3.,30.,300.][r['dev'].index(max(r['dev']))]==r['lam']
                    for t,n in r['ep'].items():sources[t]+=n
            assert u['training_rows_tools']==[nr/10,nt/10]
            if s==T:assert set(sources.values())=={408}
    for k,z in read('graph_panel').items():
        r=graph['summary'][k]
        assert len(z)==17 and all(len(row)==5 for row in z)
        equal(r['all'],mean(map(mean,z)))
        for t,v in zip(T,zip(*z)):equal(mean(v),r['sources'][t])
    for dm in ['airline','retail']:
        g=read('graph_select_'+dm);routes=g['routes']
        v={(z['source'],z['ridge']):z['balanced'] for z in g['dev']}
        assert len(v)==155
        @lru_cache(None)
        def weight(s):return max(sum(y[T.index(t)]for t in s)for (u,l),y in v.items()if u==s)
        @lru_cache(None)
        def dp(s,k):
            if not s:return 0 if not k else -math.inf
            if len(s)<k or not k:return -math.inf
            return max(weight(u)+dp(''.join(t for t in s if t not in u),k-1)
                       for u in {a for a,b in v}if s[0]in u and set(u)<=set(s))
        for n in range(1,6):
            for m in ('greedy','exact'):
                route=routes[m+str(n)]
                assert len({a for a,b in route})==n
                for j,(a,b) in enumerate(route):
                    assert T[j]in a and all(route[T.index(t)]==[a,b]for t in a)
                utility=sum(v[tuple(r)][j]for j,r in enumerate(route))
                if m=='exact':equal(utility,dp(T,n))
                else:assert utility<=dp(T,n)+1.e-12
        for n in range(5):
            for j,k in enumerate(routes['directed'+str(n)]):
                assert T[j]in k[0] and len(k[0])<=n+1
                equal(v[tuple(k)][j],max(x[j]for (s,l),x in v.items()if len(s)<=n+1 and T[j]in s))
        for j,k in enumerate(routes['external_choice']):
            assert T[j]not in k[0]
            skip=lambda y:sum(y[:j]+y[j+1:])
            equal(skip(v[tuple(k)]),max(skip(x)for (s,l),x in v.items()if T[j]not in s))
        for j,k in enumerate(routes['external_full']):assert k[0]==T.replace(T[j],'')
        assert all(t['optimizer']['converged']for t in read('graph_controls')[dm])
    print('220 fits per ridge. 204 episodes per paired assignment. Two exact-cover DPs and all directed limits verified.')
if __name__=='__main__':verify()
