"""Offline integrity and arithmetic checks. Does not need the books or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
ARMS='share10 copy field lexical no_scope no_cursor wide dictionary attention gated_attention mean anchor global local trust chain fusion'.split()
def sha(name):return sha256((D/name).read_bytes()).hexdigest()
def load(name):return json.loads((D/name).read_bytes())
def check_file(file):
    files=set()
    for line in (D/file).read_text().splitlines():
        h,name=line.split()
        assert name==Path(name).name and name not in files and not (D/name).is_symlink()
        assert sha(name)==h
        files.add(name)
    return files
def close(x,y):
    assert math.isclose(x,y,rel_tol=1.e-11,abs_tol=2.e-5),(x,y)
def add(groups,t):
    for k in ('n','spans','pairs'):
        if k in t:assert t[k]==sum(g[k]for g in groups)
    for key in ('arms','against'):
        for name in ARMS:
            for stat,value in t[key][name].items():
                if stat=='example':continue
                close(value,sum(g[key][name][stat]for g in groups))
def groups(g,combined=False):
    for name,table in g.items():
        n=table['n']
        assert set(table['arms'])==set(table['against'])==set(ARMS)
        assert n>0
        base=table['arms']['share10']
        main=table['arms']['fusion']
        for method,v in table['arms'].items():
            rel=table['against'][method]
            assert v['gained']-v['lost']==v['hits']-base['hits']
            assert rel['gained']-rel['lost']==main['hits']-v['hits']
            assert 0<=v['lost']<=v['wrong_after_change']<=v['changed']<=n
            assert v['wrong_after_change']+v['gained']==v['changed']
            assert 0<=v['hits']<=n and v['nll']>=0 and -.0001<=v['brier']<=2*n
            if name!='stream':
                assert v['fixed']-v['broken']==v['complete']-base['complete']
                assert rel['fixed']-rel['broken']==main['complete']-v['complete']
                assert v['fixed']<=v['complete']<=table['spans']
                assert 0<=v['broken']<=base['complete']
                assert 0<=rel['opposite_pairs']<=table['pairs']
                if not combined:
                    assert table['pairs']==table['spans']//2
                    assert (rel['opposite_pairs']>0)==('example'in rel)
                    if 'example'in rel:
                        a=rel['example']
                        assert a['index']<table['pairs']
                        assert a['t'][0]+a['width'][0]<=a['t'][1]
                        ok=lambda key:sum(x==y for x,y in zip(a[key],a['width'],strict=True))
                        assert sum(a['fusion'])>sum(a['reference']) and ok('fusion')<ok('reference')
    parts=[g[k]for k in ('first','recent','distant')]
    assert sum(t['n']for t in parts)==g['all']['n']
    assert sum(t['spans']for t in parts)==g['all']['spans']
    for a in ARMS:
        for key,z in g['all']['arms'][a].items():close(sum(t['arms'][a][key]for t in parts),z)
    s=g['stream']['arms']
    r=g['recent']['arms']
    a,b=s['fusion'],s['gated_attention']
    tests=dict(spans=r['fusion']['complete']>r['dictionary']['complete'],
               stream=a['hits']>b['hits']and a['nll']<b['nll']and a['brier']<b['brier'],
               retention=a['lost']<=s['copy']['lost'])
    tests['triple']=all(tests.values())
    return tests
def diagnostics(total):
    from fractions import Fraction
    c=load('certificate.json')
    rows=[load(tag+'.json')['groups']for tag in c['order']]
    g=total['groups']
    limit=g['stream']['arms']['copy']['lost']
    assert c['heads']==ARMS and c['count']==len(ARMS)**5 and c['threshold']==limit
    assert 0<=c['satisfying']<=c['within_budget']<=c['count']
    specs=[('hits','stream','hits','gated_attention'),('spans','recent','complete','dictionary')]
    for tag,which,key,competitor in specs:
        cert=c[tag+'_dual']
        p,q=cert['rate']
        assert p>=0 and q>0
        numerator=p*limit
        target=g[which]['arms'][competitor][key]+1
        for row,item in zip(rows,cert['envelope'],strict=True):
            high=max(q*row[which]['arms'][method][key]-p*row['stream']['arms'][method]['lost']for method in ARMS)
            assert high==item['maximum']
            numerator+=high
        u=Fraction(numerator,q)
        assert u==Fraction(*cert['upper']) and cert['floor']==math.floor(u)
        assert target==cert['target'] and cert['excluded']==(u<target)
        value,ids=c['constrained_'+tag]
        assert value==sum(row[which]['arms'][ARMS[i]][key]for row,i in zip(rows,ids,strict=True))
        assert sum(row['stream']['arms'][ARMS[i]]['lost']for row,i in zip(rows,ids,strict=True))<=limit
        assert value<=u
    if c['least_loss_for_other_gates']:
        cost,ids=c['least_loss_for_other_gates']
        selected=[row['stream']['arms'][ARMS[i]]for row,i in zip(rows,ids,strict=True)]
        assert cost==sum(e['lost']for e in selected)
        assert (cost<=limit)==(c['satisfying']>0)
        assert sum(row['recent']['arms'][ARMS[i]]['complete']for row,i in zip(rows,ids,strict=True))>=c['spans_dual']['target']
        assert sum(e['hits']for e in selected)>=c['hits_dual']['target']
        for k in ('nll','brier'):assert sum(e[k]for e in selected)<g['stream']['arms']['gated_attention'][k]
    overlap=load('overlap.json')
    assert all(max(o['64'].values())==0 for o in overlap.values())

def main():
    files=check_file('SHA256SUMS')
    assert files=={p.name for p in D.iterdir()if p.is_file() and p.name!='SHA256SUMS'}
    assert check_file('SOURCE.sha256')<=files
    assert sha('PLAN_ZH.md')=='6cc622d671df27e301ceb8f79fec877b201e6e2607c0c8d1c86098258692c45e'
    assert sha('corpus.py')=='90338c933d6814cc8a70f6bb27c038a4222bbe84b4aba0e3e2faff29f02dfc07'
    assert sha('REGISTER.json')=='bba75d5c7eb7d04d2bc825aa6fe452611d17d455793afa77d105a0c198f6bcd3'
    reg=load('REGISTER.json')
    total=load('aggregate.json')
    assert total['source']==sha('SOURCE.sha256') and total['arms']==ARMS
    all_groups=[]
    seen={k:[]for k in reg['sources']}
    for key,plan in reg['streams'].items():
        entry=load(key+'.json')
        n=entry['length']
        assert n==147456==plan['length'] and entry['sequence']==plan['sha256']
        assert entry['control'] and entry['old_equal'] and entry['tail']==16384
        g=entry['groups']
        all_groups.append(g)
        assert groups(g)==total['gates'][key]
        for kind,m in plan['counts'].items():assert g[kind]['spans']==m
        assert g['stream']['n']==n and g['all']['spans']==plan['spans']
        snapshots=entry['snapshots']
        assert snapshots['direct_match'] and [s['t']for s in snapshots['tables']]==[32768,32768,131072,131072,n,n]
        for row,cert in zip(snapshots['tables'],entry['joins'],strict=True):
            assert row['raw']==cert['digest'] and cert['base']==100352
            assert cert['added']==(4096 if row['recent']else row['t'])
            assert cert['largest']<=cert['base']+cert['added']
        b=entry['bound']
        assert b['n']==n==sum(b['leading_steps'])
        assert min(b['mean_prior'])>=0 and min(b['ending'])>=0
        close(sum(b['mean_prior']),1)
        close(sum(b['ending']),1)
        assert b['identity_max_error']<1.e-5 and b['posterior_max_error']<1.e-10
        assert b['predictive_max_error']<1.e-10
        assert -.00001<=b['minimum']<=b['last']<=b['maximum']<=math.log(16)+.00001
        costs=[g['stream']['arms'][a]['nll'] for a in ARMS]
        assert b['leader']==costs[:-1].index(min(costs[:-1]))
        close(costs[-1]-min(costs[:-1]),b['last'])
        close(costs[-1],min(costs[:-1])-math.log(sum(math.exp(min(costs[:-1])-z)for z in costs[:-1])/16))
        assert sum(entry['causal']['candidates'])==n and max(entry['causal']['nll_residual'])<1.e-9
        position=0
        for seg,row in zip(plan['segments'],entry['segments'],strict=True):
            item,lo,hi=seg['source'],seg['lo'],seg['hi']
            assert position==seg['start']==row['t'] and hi-lo==row['n'] and item==row['source']
            assert all(hi<=l or lo>=h for l,h in seen[item])
            assert 0<=lo<hi<=reg['sources'][item]['length']
            seen[item].append((lo,hi))
            position+=hi-lo
            assert 0<=row['leader']<16 and 0<=row['weight']<=1.00001
            assert all(0<=z[0]<=256 for z in row['start256'])
        assert position==n
        for i,arm in enumerate(ARMS):
            for j,field in enumerate(['hits','nll','brier']):
                close(sum(row['full'][i][j]for row in entry['segments']),g['stream']['arms'][arm][field])
        costs=load('cost_'+key+'.json')
        for field in ('live','control'):
            c=costs[field]
            assert 0<c['peak_pairs']<=4096*7 and c['ring_capacity']>=4096 and c['seconds']>0
    assert len(all_groups)==5
    for name,table in total['groups'].items():add([v[name]for v in all_groups],table)
    assert groups(total['groups'],True)==total['gates']['total']
    diagnostics(total)
    print('Verified all files, per-stream and pooled metrics, recorded bounds and control checks',total['gates']['total'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main()
